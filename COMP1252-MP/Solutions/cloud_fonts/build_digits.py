"""Rebuild the ten equal-width Prata digits. Only needed when updating Prata."""

from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont


def build():
    directory = Path(__file__).parent
    font = TTFont(directory / "prata.woff2", recalcTimestamp=False)
    options = subset.Options()
    options.hinting = False
    options.layout_features = []
    digits = subset.Subsetter(options)
    digits.populate(text="0123456789")
    digits.subset(font)

    # Prata has no tabular figures. Centre each outline in the widest digit's
    # advance, leaving the shapes and the original heading font untouched.
    names = font.getBestCmap().values()
    metrics = font["hmtx"]
    width = max(metrics[name][0] for name in names)
    for name in names:
        advance, bearing = metrics[name]
        offset = (width - advance) // 2
        font["glyf"][name].coordinates.translate((offset, 0))
        metrics[name] = width, bearing + offset

    family = "Prata Table Digits"
    for record in font["name"].names:
        if record.nameID in (1, 3, 4, 16):
            record.string = family
        elif record.nameID == 6:
            record.string = "PrataTableDigits-Regular"
    font.save(directory / "prata-digits.woff2")


if __name__ == "__main__":
    build()
