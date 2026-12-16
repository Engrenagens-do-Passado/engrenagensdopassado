"""Distance rules shared by Engrenagens character and scenery recipes."""
from bisect import bisect_right
from math import isfinite


def detail_index(depth, cuts, previous=None, margin=0):
    """Choose the farther band at a cut, with an optional dead zone on return trips."""
    if not isfinite(depth) or depth < 0 or not isfinite(margin) or margin < 0:
        raise ValueError('Invalid depth or LOD margin')
    if any(not isfinite(cut) or cut <= start for start, cut in zip((0, *cuts), cuts)):
        raise ValueError('LOD thresholds must be positive and increasing')
    if previous is None:
        return bisect_right(cuts, depth)
    if not 0 <= previous <= len(cuts):
        raise ValueError('Unknown previous LOD')
    # Clamp the old choice to the allowed range, including multi-band jumps.
    return max(bisect_right(cuts, depth-margin),
               min(previous, bisect_right(cuts, depth+margin)))
