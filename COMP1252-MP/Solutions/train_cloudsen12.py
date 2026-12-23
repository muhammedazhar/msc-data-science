#!/usr/bin/env python3
"""Train a compact four-class encoder-decoder on the separated CloudSEN12+ crops."""

import argparse
from bisect import bisect_right
from contextlib import ExitStack
from itertools import accumulate
import math
import os
from pathlib import Path

import download_cloudsen12 as data
from download_cloudsen12 import require
import prepare_cloudsen12 as prep

MODEL = prep.train.ROOT / "model-b8"
SEED = 1252
BATCH = 8
EPOCHS = 4
STEPS = 400  # maximum updates in one guarded worker
WEIGHTS = (1.0, 1.0, 1.5, 1.5)
CLASSES = ("clear", "thick", "thin", "shadow")


def network():
    import torch
    from torch import nn
    from torch.nn import functional as F

    def block(source, channels, kernel=3):
        return nn.Sequential(nn.Conv2d(source, channels, kernel, padding=kernel//2, bias=False),
                             nn.BatchNorm2d(channels), nn.ReLU())

    def down(source, channels):
        return nn.Sequential(nn.AvgPool2d(2), block(source, channels), block(channels, channels))

    def merge(local, context):
        return torch.cat([local, F.interpolate(context, size=local.shape[-2:], mode="nearest")], dim=1)

    class CloudNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.spectral = nn.Sequential(block(10, 24, 1), block(24, 16, 1))
            self.half_grid = down(16, 24)
            self.quarter_grid = down(24, 32)
            self.context = down(32, 32)
            self.up_quarter = block(64, 24)
            self.up_half = block(48, 24)
            self.head = nn.Sequential(block(40, 24, 1), nn.Conv2d(24, 4, 1))

        def forward(self, x):
            a = self.spectral(x)
            b = self.half_grid(a)
            c = self.quarter_grid(b)
            d = self.up_quarter(merge(c, self.context(c)))
            e = self.up_half(merge(b, d))
            return self.head(merge(a, e))

    return CloudNet()


def schedule(step, total):
    warm = min(100, total//10)
    if step < warm:
        return .003*(step+1)/warm
    phase = (step-warm)/max(total-1-warm, 1)
    return .0001 + .0029*(1+math.cos(math.pi*phase))/2


def objective(logits, labels):
    """One weighted cross entropy contribution per original valid 10 m label."""
    import torch
    votes = labels * logits.new_tensor(WEIGHTS)[None, :, None, None]
    weight = votes.sum()
    require(weight.item() > 0, "No valid training labels")
    loss = -(votes * torch.log_softmax(logits, dim=1)).sum()/weight
    require(math.isfinite(loss.item()), "Non-finite segmentation loss")
    return loss, weight.item()


def read_batch(files, ends, indices, step):
    import numpy as np
    rng = np.random.default_rng([SEED, step])
    batch = np.empty((len(indices), *prep.SHAPE), dtype="<f4")
    for i, index in enumerate(indices):
        shard = bisect_right(ends, index)
        offset = int(index) - (ends[shard-1] if shard else 0)
        stream = files[shard]
        stream.seek(offset*prep.SAMPLE_BYTES)
        sample = np.frombuffer(stream.read(prep.SAMPLE_BYTES), dtype="<f4").reshape(prep.SHAPE)
        if rng.integers(2):
            sample = sample[:, :, ::-1]
        batch[i] = np.rot90(sample, rng.integers(4), axes=(1, 2))
    return batch


def config(cache):
    import importlib.metadata as packages
    counts, digest = prep.cache_info(cache)
    manifest = data.json_read(cache / "plan/metadata.json")
    require(manifest["eligible"] == 9014 and manifest["locations"] == 2250 and
            manifest["selection_sha256"] == prep.ROSTER_SHA256 and
            manifest["implementation"] == prep.implementation(), "Wrong training split")
    return {"sample_counts": counts, "samples_sha256": digest,
            "selection_sha256": manifest["selection_sha256"], "classes": list(CLASSES),
            "torch": packages.version("torch"), "numpy": packages.version("numpy"),
            "implementation": data.digest(__file__), "preparation": data.digest(prep.__file__),
            "seed": SEED, "class_weights": list(WEIGHTS), "batch_size": BATCH, "epochs": EPOCHS,
            "steps_per_epoch": math.ceil(sum(counts)/BATCH)}


def checkpoint(root, number):
    return root / f"{number:03d}"


def restore(path, model, optimizer=None):
    import torch
    meta = data.json_read(path / "metadata.json")
    require(data.digest(path / "weights.pt") == meta["weights_sha256"], "Checkpoint mismatch")
    state = torch.load(path / "weights.pt", map_location="cpu", weights_only=True)
    model.load_state_dict(state["model"])
    if optimizer is not None:
        optimizer.load_state_dict(state["optimizer"])
    return meta


def run(args, settings):
    from run_pilot_checks import configure_cpu
    import numpy as np

    torch = configure_cpu(SEED)
    model = network()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.003, weight_decay=.0001,
                                  foreach=False, fused=False)
    previous = None
    if args.batch:
        meta = restore(checkpoint(args.output, args.batch-1), model, optimizer)
        require(meta["end_step"] == args.batch*STEPS and meta["config"] == settings,
                "Wrong previous checkpoint")
        previous = meta["weights_sha256"]

    counts = settings["sample_counts"]
    ends = list(accumulate(counts))
    steps_per_epoch = settings["steps_per_epoch"]
    total = EPOCHS * steps_per_epoch
    start, end = args.batch*STEPS, min((args.batch+1)*STEPS, total)
    model.train()
    labels_seen = np.zeros(4, dtype=np.int64)
    losses, order, last_epoch = {}, None, None
    with ExitStack() as stack:
        files = [stack.enter_context((args.cache / f"{n:02d}/samples.bin").open("rb"))
                 for n in range(len(counts))]
        for step in range(start, end):
            epoch, i = divmod(step, steps_per_epoch)
            if epoch != last_epoch:
                order = np.random.default_rng(SEED+epoch).permutation(ends[-1])
                last_epoch = epoch
            indices = order[i*BATCH:(i+1)*BATCH]
            raw = read_batch(files, ends, indices, step)
            x = torch.from_numpy(raw[:, :10]).contiguous()
            labels = torch.from_numpy(raw[:, 10:]).contiguous()
            labels_seen += raw[:, 10:].sum(axis=(0, 2, 3), dtype=np.int64)
            optimizer.param_groups[0]["lr"] = schedule(step, total)
            optimizer.zero_grad(set_to_none=True)
            loss, weight = objective(model(x), labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5, error_if_nonfinite=True)
            optimizer.step()
            stats = losses.setdefault(str(epoch+1), {"weighted_loss": 0., "weight": 0., "samples": 0})
            stats["weighted_loss"] += loss.item()*weight
            stats["weight"] += weight
            stats["samples"] += len(indices)
    require(all(torch.isfinite(p).all() for p in model.parameters()), "Non-finite parameters")
    dest = args.worker_output / "weights.pt"
    torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict()}, dest)
    data.finish(args.worker_output, {"config": settings, "previous_sha256": previous,
                "weights_sha256": data.digest(dest), "start_step": start, "end_step": end,
                "parameters": sum(p.numel() for p in model.parameters()),
                "class_counts": labels_seen.tolist(), "loss": losses})


def final_checkpoint(root):
    settings = data.json_read(checkpoint(root, 0) / "metadata.json")["config"]
    require(settings["implementation"] == data.digest(__file__)
            and settings["preparation"] == data.digest(prep.__file__), "Model code has changed")
    total = settings["steps_per_epoch"]*EPOCHS
    path = checkpoint(root, (total-1)//STEPS)
    meta = data.json_read(path / "metadata.json")
    require(meta["end_step"] == total and meta["config"] == settings, "Incomplete training")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=prep.CACHE)
    parser.add_argument("--output", type=Path, default=MODEL)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
        run(args, data.json_read(args.output / "config.json"))
        return
    settings = config(args.cache)
    args.output.mkdir(exist_ok=True, parents=True)
    path = args.output / "config.json"
    if not path.exists():
        data.json_write(path, settings)
    require(data.json_read(path) == settings, "Incompatible training run")
    total = settings["steps_per_epoch"]*EPOCHS
    previous = None
    seen = [0]*4
    for n in range(math.ceil(total/STEPS)):
        path = checkpoint(args.output, n)
        if not path.exists():
            data.guarded_batch(__file__, path, n)
        meta = data.json_read(path / "metadata.json")
        require(meta["config"] == settings and meta["start_step"] == n*STEPS
                and meta["end_step"] == min((n+1)*STEPS, total)
                and meta["previous_sha256"] == previous
                and data.digest(path / "weights.pt") == meta["weights_sha256"],
                "Training checkpoint failed verification")
        previous = meta["weights_sha256"]
        seen = [a+b for a, b in zip(seen, meta["class_counts"])]
    expected = [data.json_read(args.cache / f"{n:02d}/metadata.json")["class_counts"]
                for n in range(len(settings["sample_counts"]))]
    require(seen == [sum(column)*EPOCHS for column in zip(*expected)], "Label totals changed")
    print(f"Verified all {total} steps. Final model in {final_checkpoint(args.output)}")


if __name__ == "__main__":
    main()
