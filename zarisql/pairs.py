"""An optional two-position deduction from ordinary and weighted residuals."""

from .recovery import Pair


def solve_pair(indices: tuple[int, ...], ordinary: Pair, weighted: Pair, bounds: Pair):
    """Return two source values only if both equations have exact valid solutions."""
    if len(indices) != 2 or indices[0] >= indices[1]:
        raise ValueError("need exactly two ordered, distinct positions")
    i, j = indices

    def split(total, moment):
        second, remainder = divmod(moment - i * total, j - i)
        if remainder:
            raise ValueError("non-integral weighted solution")
        return total - second, second

    amounts = split(ordinary[0], weighted[0])
    validity = split(ordinary[1], weighted[1])
    result = []
    for amount, valid in zip(amounts, validity, strict=True):
        if valid == 0 and amount == 0:
            result.append(None)
        elif valid == 1 and bounds[0] <= amount <= bounds[1]:
            result.append(amount)
        else:
            raise ValueError("inconsistent weighted sum or validity")
    return tuple(result)
