"""Check boundary decisions independently by enumerating possible values on a small grid."""

from itertools import combinations_with_replacement, product

from research_project.medical_review.claim_interval import compare_interval


def test_containment_against_exhaustive_grid_with_open_and_closed_boundaries():
    # Integers here represent quarter units, so each open subinterval between relevant
    # endpoints contains a grid point. For displayed integers the rounding radius is 2.
    endpoints = (-1, 0, 1)
    for (lo, hi), (a, b), left, right, rounded in product(
        combinations_with_replacement(endpoints, 2),
        combinations_with_replacement(endpoints, 2),
        (False, True),
        (False, True),
        (False, True),
    ):
        if a == b and not (left and right):
            continue
        ci = {"lower": str(lo), "upper": str(hi), "precision": "rounded" if rounded else "exact"}
        region = {
            "lower": str(a),
            "upper": str(b),
            "lower_inclusive": left,
            "upper_inclusive": right,
        }
        allowed = set(range(4 * a + (not left), 4 * b + right))
        offsets = (-2, 0, 2) if rounded else (0,)
        relations = set()
        for dl, du in product(offsets, repeat=2):
            possible = set(range(4 * lo + dl, 4 * hi + du + 1))
            if possible:
                relations.add(
                    "supported_across_interval"
                    if possible <= allowed
                    else "incompatible_at_reported_level"
                    if possible.isdisjoint(allowed)
                    else "not_established"
                )
        expected = relations.pop() if len(relations) == 1 else "cannot_assess"
        assert compare_interval(ci, region) == expected, (ci, region)
