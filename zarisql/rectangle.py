"""One free integer in a fully numeric 2 × 2 block of erasures."""

from .recovery import Pair


def interval(rows: Pair, columns: Pair, bounds: Pair) -> Pair:
    """Intersect the four cell bounds after eliminating three variables."""
    top, bottom = rows
    left, right = columns
    low, high = bounds
    if top + bottom != left + right:
        raise ValueError("row and column sums disagree")
    # In row order the cells are x, top-x, left-x and bottom-left+x.
    start = max(low, top - high, left - high, low - bottom + left)
    end = min(high, top - low, left - low, high - bottom + left)
    if start > end:
        raise ValueError("no in-range completion")
    return start, end


def enumerate_block(rows: Pair, columns: Pair, bounds: Pair, threshold: int):
    """Check the interval over the whole domain. Keep one witness per outcome."""
    start, end = interval(rows, columns, bounds)
    low, high = bounds
    witnesses, counts = {}, {}
    for a in range(low, high + 1):
        b = rows[0] - a
        c = columns[0] - a
        d = columns[1] - b
        values = (a, b, c, d)
        valid = c + d == rows[1] and all(low <= v <= high for v in values)
        if valid != (start <= a <= end):
            raise AssertionError("analytic bounds disagree with enumeration")
        if valid:
            reached = max(values) >= threshold
            counts[reached] = counts.get(reached, 0) + 1
            # Prefer a small spread for display. This is not an estimate.
            old = witnesses.get(reached)
            if old is None or max(values) - min(values) < max(old) - min(old):
                witnesses[reached] = values
    return (start, end), counts, witnesses


def check_ordered(margins, maximum: int) -> None:
    """Can several numeric rectangles be ordered pointwise, largest first?

    Each margin gives top, bottom, left and right sums. Split the capacity
    into differences between successive fields, including both end caps.
    The differences must be nonnegative, and must add to maximum at each
    point. Checking their free integers at the first cell suffices because
    all four margins telescope to twice maximum.
    """
    previous = (2 * maximum,) * 4
    low = high = 0
    for current in [*margins, (0,) * 4]:
        differences = tuple(a - b for a, b in zip(previous, current, strict=True))
        start, end = interval(differences[:2], differences[2:], (0, maximum))
        low += start
        high += end
        previous = current
    if not low <= maximum <= high:
        raise ValueError("no jointly ordered completion")
