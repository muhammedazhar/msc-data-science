"""Train one fold of the baseline and predict its held-out blocks.

Fold k is the test fold, fold k + 1 the validation fold, and the other three
are used for training. The validation fold picks the checkpoint and the
decision threshold. The test fold is predicted once, at the end.

    python train.py --fold 0 [--cache DIR] [--steps 3000]

Writes Results/fold<k>.json and Results/model_fold<k>.pt, and saves the
outputs for the test blocks in the cache for evaluate.py.
"""

import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

import common as c

CROP = 128
BATCH = 16
JITTER = 48            # a crop centre is moved up to this far from its target pixel
CHECK_EVERY = 500      # steps between validation checks and rounds of mining
CHECK_BLOCKS = 24      # validation blocks scored at each check
MINE_BLOCKS = 64       # training blocks searched for false alarms in each round
MINE_PER_BLOCK = 40    # false-alarm pixels kept per block


class UNet(nn.Module):
    """A small U-Net: four resolutions, two 3 x 3 convolutions at each."""

    def __init__(self, channels=c.N_FEATURES, widths=(16, 32, 64, 128)):
        super().__init__()

        def stage(a, b):
            return nn.Sequential(nn.Conv2d(a, b, 3, padding=1, bias=False), nn.BatchNorm2d(b), nn.ReLU(True),
                                 nn.Conv2d(b, b, 3, padding=1, bias=False), nn.BatchNorm2d(b), nn.ReLU(True))

        self.scale = nn.BatchNorm2d(channels)   # learns the input scaling
        self.down = nn.ModuleList(stage(a, b) for a, b in zip((channels,) + widths[:-1], widths))
        self.up = nn.ModuleList(nn.ConvTranspose2d(b, a, 2, stride=2) for a, b in zip(widths[:-1], widths[1:]))
        self.merge = nn.ModuleList(stage(2 * a, a) for a in widths[:-1])
        self.head = nn.Conv2d(widths[0], 1, 1)

    def forward(self, x):
        x, skips = self.scale(x), []
        for i, stage in enumerate(self.down):
            x = stage(x if i == 0 else F.max_pool2d(x, 2))
            skips.append(x)
        for i in reversed(range(len(self.up))):
            x = self.merge[i](torch.cat([self.up[i](x), skips[i]], dim=1))
        return self.head(x)[:, 0]


class Sample:
    """One block on two dates, read lazily from the cache."""

    def __init__(self, cache, row):
        name = "{tile}_{day}_r{r:02d}_c{c:02d}.npy"
        key = dict(tile=row["tile"], r=int(row["row"]), c=int(row["col"]))
        self.id, self.fold = row["id"], int(row["fold"])
        self.pre = np.load(cache / "bands" / name.format(day=row["pre"], **key), mmap_mode="r")
        self.post = np.load(cache / "bands" / name.format(day=row["post"], **key), mmap_mode="r")
        self.ids = np.load(cache / "labels" / f"{row['id']}.npy", mmap_mode="r")
        scl = [np.load(cache / "scl" / name.format(day=row[d], **key)) for d in ("pre", "post")]
        self.valid = c.upsample2(c.valid_mask(scl[0]) & c.valid_mask(scl[1]))
        self.shape = self.valid.shape
        ids = np.asarray(self.ids)
        self.parts = [np.argwhere((ids == i) & self.valid) for i in np.unique(ids[ids > 0])]
        self.parts = [p for p in self.parts if len(p)]

    def crop(self, top, left, size=CROP):
        window = np.s_[top:top + size, left:left + size]
        x = c.features(np.asarray(self.pre[(slice(None),) + window]),
                       np.asarray(self.post[(slice(None),) + window]))
        return x, np.asarray(self.ids[window]) > 0, self.valid[window]

    def corner(self, centre):
        return tuple(int(np.clip(centre[i] - CROP // 2, 0, self.shape[i] - CROP)) for i in (0, 1))

    def whole(self):
        """Features, labels and validity for the full block."""
        return c.features(np.asarray(self.pre), np.asarray(self.post)), np.asarray(self.ids) > 0, self.valid


def load_samples(cache):
    with open(c.HERE / "samples.csv") as handle:
        return [Sample(cache, row) for row in csv.DictReader(handle) if row["used"] == "yes"]


def draw(samples, rng, mined):
    """One training crop. Without mined false alarms: half on a labelled
    clear-cut, half anywhere. With them: a third each on a labelled clear-cut,
    on a false alarm of the current model, and anywhere."""
    kind = rng.random() * (3 if mined else 2)
    if kind >= 2:
        i, target = mined[rng.integers(len(mined))]
        s = samples[i]
    else:
        s = samples[rng.integers(len(samples))]
        part = s.parts[rng.integers(len(s.parts))]
        target = part[rng.integers(len(part))]
    if kind >= 1:
        top, left = s.corner(target + rng.integers(-JITTER, JITTER + 1, 2))
    else:
        for _ in range(10):
            top, left = (int(rng.integers(0, s.shape[i] - CROP + 1)) for i in (0, 1))
            if s.valid[top:top + CROP, left:left + CROP].mean() >= 0.5:
                break
    x, y, v = s.crop(top, left)
    k, flip = int(rng.integers(4)), rng.random() < 0.5      # the eight symmetries of a square
    x, y, v = (np.rot90(a, k, axes=(-2, -1)) for a in (x, y, v))
    if flip:
        x, y, v = (a[..., ::-1] for a in (x, y, v))
    return np.ascontiguousarray(x), np.ascontiguousarray(y), np.ascontiguousarray(v)


def loss_fn(logits, y, v):
    """Binary cross-entropy plus soft Dice, both over the valid pixels only."""
    bce = (F.binary_cross_entropy_with_logits(logits, y, reduction="none") * v).sum() / v.sum().clamp(min=1)
    p = torch.sigmoid(logits) * v
    dice = 1 - (2 * (p * y).sum() + 1) / (p.sum() + (y * v).sum() + 1)
    return bce + dice


def run(model, x):
    """Forward pass in bfloat16 and channels-last, which is fast on recent CPUs."""
    with torch.autocast("cpu", dtype=torch.bfloat16):
        return model(x.contiguous(memory_format=torch.channels_last)).float()


@torch.no_grad()
def predict_block(model, sample):
    """Logits of a whole block in one pass, with its labels and validity."""
    x, y, v = sample.whole()
    h, w = v.shape
    pad = (0, -w % 16, 0, -h % 16)
    return run(model, F.pad(torch.from_numpy(x)[None], pad, mode="reflect"))[0, :h, :w].numpy(), y, v


def score_blocks(model, samples):
    """Best pixel F1 over whole blocks and the output level that gives it."""
    pos, neg = np.zeros(c.LEVELS, np.int64), np.zeros(c.LEVELS, np.int64)
    for s in samples:
        logit, y, v = predict_block(model, s)
        level = c.to_level(logit)
        pos += np.bincount(level[v & y], minlength=c.LEVELS)
        neg += np.bincount(level[v & ~y], minlength=c.LEVELS)
    tp, fp = np.cumsum(pos[::-1])[::-1], np.cumsum(neg[::-1])[::-1]
    f1 = 2 * tp / np.maximum(tp + fp + pos.sum(), 1)
    return float(f1.max()), int(np.argmax(f1))


def mine(model, samples, rng):
    """Pixels the current model wrongly flags on training blocks."""
    found = []
    for i in rng.permutation(len(samples))[:MINE_BLOCKS]:
        logit, y, v = predict_block(model, samples[i])
        wrong = np.argwhere((logit > 0) & ~y & v)
        found += [(int(i), p) for p in wrong[rng.permutation(len(wrong))[:MINE_PER_BLOCK]]]
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fold", type=int, required=True)
    parser.add_argument("--cache", type=Path, default=c.HERE / "cache")
    parser.add_argument("--steps", type=int, default=3000)
    args = parser.parse_args()
    started = time.time()
    torch.manual_seed(c.SEED + args.fold)
    rng = np.random.default_rng(c.SEED + args.fold)

    samples = load_samples(args.cache)
    test = [s for s in samples if s.fold == args.fold]
    validation = [s for s in samples if s.fold == (args.fold + 1) % c.FOLDS]
    train = [s for s in samples if s.fold not in (args.fold, (args.fold + 1) % c.FOLDS)]
    print(f"fold {args.fold}: train {len(train)}, validation {len(validation)}, test {len(test)} samples", flush=True)

    check = [validation[i] for i in np.random.default_rng(c.SEED).permutation(len(validation))[:CHECK_BLOCKS]]
    model = UNet().to(memory_format=torch.channels_last)
    optimiser = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, max_lr=2e-3, total_steps=args.steps)
    log, best, running, mined = [], dict(f1=-1.0), 0.0, []
    weights = c.RESULTS / f"model_fold{args.fold}.pt"
    c.RESULTS.mkdir(exist_ok=True)

    for step in range(1, args.steps + 1):
        model.train()
        x, y, v = (torch.from_numpy(np.stack(a)) for a in zip(*(draw(train, rng, mined) for _ in range(BATCH))))
        loss = loss_fn(run(model, x), y.float(), v.float())
        optimiser.zero_grad()
        loss.backward()
        optimiser.step()
        schedule.step()
        running += loss.item()
        if step % CHECK_EVERY == 0 or step == args.steps:
            model.eval()
            f1, _ = score_blocks(model, check)
            n = step % CHECK_EVERY or CHECK_EVERY
            log.append(dict(step=step, train_loss=round(running / n, 4), validation_f1=round(f1, 4),
                            mined_false_alarms=len(mined), seconds=round(time.time() - started)))
            print(log[-1], flush=True)
            running = 0.0
            if f1 > best["f1"]:
                best = dict(f1=f1, step=step)
                torch.save(model.state_dict(), weights)
            if step < args.steps:
                mined = mine(model, train, rng)

    # Choose the threshold on all validation blocks with the best checkpoint.
    model.load_state_dict(torch.load(weights))
    model.eval()
    validation_f1, level = score_blocks(model, validation)
    print(f"threshold level {level}, validation F1 {validation_f1:.3f}", flush=True)

    # Predict the held-out blocks once and keep the outputs for evaluate.py.
    out = args.cache / "predictions"
    out.mkdir(exist_ok=True)
    for s in test:
        np.save(out / f"{s.id}.npy", c.to_level(predict_block(model, s)[0]))

    result = dict(fold=args.fold, steps=args.steps, batch=BATCH, crop=CROP,
                  parameters=sum(p.numel() for p in model.parameters()),
                  train_samples=len(train), validation_samples=len(validation), test_samples=len(test),
                  best_step=best["step"], threshold_level=level,
                  threshold_probability=round(c.level_probability(level), 4),
                  validation_f1=round(validation_f1, 4),
                  seconds=round(time.time() - started), torch=torch.__version__, log=log)
    (c.RESULTS / f"fold{args.fold}.json").write_text(json.dumps(result, indent=1) + "\n")
    print(f"fold {args.fold} done in {result['seconds']} s", flush=True)


if __name__ == "__main__":
    main()
