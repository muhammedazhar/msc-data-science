"""Agreement between two cloud masks on pixels with two definite labels."""

from cloud_review_db import CLASSES, PIXELS, UNCERTAIN, summary
from prepare_cloud_review import require


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _report(matrix, human_only, ai_only, both):
    """Rows are human labels. Columns are AI labels."""
    human = [sum(row) for row in matrix]
    ai = [sum(column) for column in zip(*matrix)]
    scored = sum(human)
    matches = sum(matrix[i][i] for i in range(4))
    # For binary agreement, crossing between thick and thin cloud still counts
    # as a match. The same applies to clear sky and cloud shadow.
    binary_matches = matches + matrix[1][2] + matrix[2][1] + matrix[0][3] + matrix[3][0]
    classes = {}
    for i, name in enumerate(CLASSES):
        same = matrix[i][i]
        classes[name] = dict(human=human[i], ai=ai[i],
                             precision=_ratio(same, ai[i]), recall=_ratio(same, human[i]),
                             f1=_ratio(2 * same, human[i] + ai[i]),
                             iou=_ratio(same, human[i] + ai[i] - same))

    # Scale observed and expected agreement by scored squared. This keeps
    # kappa's denominator exactly zero if both sides always use one class.
    expected = sum(h * a for h, a in zip(human, ai))
    return dict(total=scored + human_only + ai_only + both, scored=scored,
                human_only_uncertain=human_only, ai_only_uncertain=ai_only, both_uncertain=both,
                matrix=matrix, matches=matches, disagreed=scored - matches,
                agreement=_ratio(matches, scored), cloud_agreement=_ratio(binary_matches, scored),
                kappa=_ratio(matches * scored - expected, scored * scored - expected),
                classes=classes)


def compare(human: bytes, ai: bytes):
    """Compare two complete 256 × 256 masks, excluding uncertainty on either side."""
    import numpy as np

    for mask in (human, ai):
        require(isinstance(mask, (bytes, bytearray)) and summary(mask)[0] == PIXELS,
                "Agreement requires a complete mask from each reviewer")
    h = np.frombuffer(human, dtype="uint8")
    a = np.frombuffer(ai, dtype="uint8")
    h_unknown, a_unknown = h == UNCERTAIN, a == UNCERTAIN
    use = ~(h_unknown | a_unknown)
    counts = np.bincount(4 * h[use] + a[use], minlength=16).reshape(4, 4)
    return _report(counts.tolist(), int((h_unknown & ~a_unknown).sum()),
                   int((a_unknown & ~h_unknown).sum()), int((h_unknown & a_unknown).sum()))


def combine(reports):
    """Pool pixel counts before computing rates, including crops with no shared labels."""
    import numpy as np

    matrix = np.zeros((4, 4), dtype="int64")
    human_only = ai_only = both = total = 0
    for report in reports:
        matrix += report["matrix"]
        human_only += report["human_only_uncertain"]
        ai_only += report["ai_only_uncertain"]
        both += report["both_uncertain"]
        total += report["total"]
    require(total > 0, "At least one observation is required")
    result = _report(matrix.tolist(), human_only, ai_only, both)
    require(result["total"] == total, "Inconsistent pixel counts")
    return result
