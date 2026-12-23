#!/usr/bin/env python3
"""Fine-tune the frozen V1 network on local and wider training views."""

import argparse
from contextlib import ExitStack
from itertools import accumulate
import math
import os
from pathlib import Path

import download_cloudsen12 as data
from download_cloudsen12 import require
import prepare_cloudseg_context as views
import train_cloudsen12 as v1

MODEL = views.ROOT / "model"
SEED = 1253
EPOCHS = 4
STEPS = 800
WEIGHTS = (1., 1., 1.8, 2.25)
DICE_WEIGHT = .5


def objective(logits, votes):
    """Treat each valid expert label as one vote, even in a mixed 20 m cell."""
    import torch

    counts = votes.sum(dim=1, keepdim=True)
    weighted = votes * logits.new_tensor(WEIGHTS)[None, :, None, None]
    mass = weighted.sum()
    require(mass.item() > 0, "No labelled cells in this batch")
    logp = torch.log_softmax(logits, dim=1)
    ce = -(weighted*logp).sum()/mass
    probability = logp.exp()
    axes = (0, 2, 3)
    observed = votes.sum(dim=axes)
    overlap = (probability*votes).sum(dim=axes)
    predicted = (probability*counts).sum(dim=axes)
    present = observed > 0
    dice = 2*overlap[present]/(observed[present]+predicted[present])
    loss = ce + DICE_WEIGHT*(1-dice.mean())
    require(math.isfinite(loss.item()), "Non-finite V2 loss")
    return loss


def initial(root):
    old = data.json_read(views.V1 / "training.json")
    path = v1.final_checkpoint(root)
    require(data.digest(path / "weights.pt") == old["weights_sha256"] and
            data.json_read(path / "metadata.json")["config"] == old["config"],
            "Expected the published V1 checkpoint")
    return path


def settings(args):
    native, native_hash = views.check_native(args.cache)
    contexts = views.check_context(args.context)
    counts = native + [r["samples"] for r in contexts]
    original = data.json_read(views.V1 / "training.json")
    initial(args.initial)
    return {"native_sha256": native_hash, "sample_counts": counts,
            "context_sha256": data.object_hash([r["samples_sha256"] for r in contexts]),
            "source_checkpoint": original["weights_sha256"], "selection": views.prep.ROSTER_SHA256,
            "implementation": data.digest(__file__), "context_code": data.digest(views.__file__),
            "v1_code": data.digest(v1.__file__), "batch_size": v1.BATCH,
            "class_weights": list(WEIGHTS), "dice_weight": DICE_WEIGHT, "seed": SEED,
            "epochs": EPOCHS, "steps_per_epoch": math.ceil(sum(counts)/v1.BATCH)}


def paths(args):
    for root in (args.cache, args.context):
        for i in range(len(views.prep.SHARDS)):
            yield root / f"{i:02d}"


def train(args, config):
    from run_pilot_checks import configure_cpu
    import numpy as np

    torch = configure_cpu(SEED)
    model = v1.network()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.0015, weight_decay=.0001,
                                  foreach=False, fused=False)
    start = args.batch * STEPS
    if start:
        previous = v1.restore(v1.checkpoint(args.output, args.batch-1), model, optimizer)
        require(previous["config"] == config and previous["end_step"] == start, "Wrong resume point")
    else:
        previous = v1.restore(initial(args.initial), model)
    per_epoch = config["steps_per_epoch"]
    total = EPOCHS*per_epoch
    end = min(total, start+STEPS)
    ends = list(accumulate(config["sample_counts"]))
    epoch_index = None
    samples = {}
    seen = np.zeros(4, dtype=np.int64)
    model.train()
    with ExitStack() as stack:
        streams = [stack.enter_context((p / "samples.bin").open("rb")) for p in paths(args)]
        for step in range(start, end):
            epoch, i = divmod(step, per_epoch)
            if epoch_index != epoch:
                order = np.random.default_rng(SEED+epoch).permutation(ends[-1])
                epoch_index = epoch
            indices = order[i*v1.BATCH:(i+1)*v1.BATCH]
            raw = v1.read_batch(streams, ends, indices, step+SEED)
            seen += raw[:, 10:].sum(axis=(0, 2, 3), dtype=np.int64)
            x = torch.from_numpy(raw[:, :10]).contiguous()
            labels = torch.from_numpy(raw[:, 10:]).contiguous()
            optimizer.zero_grad(set_to_none=True)
            optimizer.param_groups[0]["lr"] = .5*v1.schedule(step, total)
            loss = objective(model(x), labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5., error_if_nonfinite=True)
            optimizer.step()
            stats = samples.setdefault(str(epoch+1), {"samples": 0, "loss_sum": 0., "steps": 0})
            stats["samples"] += len(indices)
            stats["loss_sum"] += loss.item()
            stats["steps"] += 1
    require(all(torch.isfinite(p).all() for p in model.parameters()), "Non-finite weights")
    dest = args.worker_output / "weights.pt"
    torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict()}, dest)
    data.finish(args.worker_output, {"config": config, "start_step": start, "end_step": end,
                "previous_sha256": previous["weights_sha256"], "weights_sha256": data.digest(dest),
                "class_counts": seen.tolist(), "epochs": samples})


def check_step(root, config, n, previous):
    path = v1.checkpoint(root, n)
    meta = data.json_read(path / "metadata.json")
    total = EPOCHS*config["steps_per_epoch"]
    require(meta["config"] == config and meta["previous_sha256"] == previous and
            meta["start_step"] == n*STEPS and meta["end_step"] == min(total, (n+1)*STEPS) and
            data.digest(path / "weights.pt") == meta["weights_sha256"], "Invalid checkpoint chain")
    return meta


def final_checkpoint(root):
    config = data.json_read(root / "config.json")
    require(config["implementation"] == data.digest(__file__) and
            config["context_code"] == data.digest(views.__file__) and
            config["v1_code"] == data.digest(v1.__file__) and
            config["source_checkpoint"] == data.json_read(views.V1 / "training.json")["weights_sha256"],
            "Different training implementation or starting weights")
    n = (EPOCHS*config["steps_per_epoch"]-1)//STEPS
    previous = config["source_checkpoint"]
    for i in range(n+1):
        previous = check_step(root, config, i, previous)["weights_sha256"]
    return v1.checkpoint(root, n)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=views.prep.CACHE)
    parser.add_argument("--context", type=Path, default=views.CACHE)
    parser.add_argument("--initial", type=Path, default=v1.MODEL)
    parser.add_argument("--output", type=Path, default=MODEL)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    path = args.output / "config.json"
    if args.worker_output:
        os.nice(10)
        train(args, data.json_read(path))
        return
    config = settings(args)
    args.output.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        data.json_write(path, config)
    require(data.json_read(path) == config, "Existing training configuration differs")
    seen = [0]*4
    samples = [0]*EPOCHS
    previous = config["source_checkpoint"]
    total = config["steps_per_epoch"]*EPOCHS
    for n in range(math.ceil(total/STEPS)):
        target = v1.checkpoint(args.output, n)
        if not target.exists():
            data.guarded_batch(__file__, target, n)
        record = check_step(args.output, config, n, previous)
        previous = record["weights_sha256"]
        seen = [a+b for a, b in zip(seen, record["class_counts"])]
        for epoch, stats in record["epochs"].items():
            samples[int(epoch)-1] += stats["samples"]
    counts = [data.json_read(p / "metadata.json")["class_counts"] for p in paths(args)]
    require(seen == [EPOCHS*sum(col) for col in zip(*counts)] and
            samples == [sum(config["sample_counts"])]*EPOCHS, "Incomplete training coverage")
    print(f"Verified {total} updates in {final_checkpoint(args.output)}")


if __name__ == "__main__":
    main()
