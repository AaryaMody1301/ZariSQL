"""Two small examples with synthetic, already-masked inputs. Run with -B -S."""

from datetime import date

from zarisql.contract import FACTORY
from zarisql.core import Domain, Gap, Grid, Padding, solve
from zarisql.repair import table_evidence


def balance():
    grid = Grid(
        Domain("balance", -10000, 10000, scale=2),
        {(2, 1): -250, (2, 2): Gap.ERASED, (2, 3): None, (2, 4): Padding.STRUCTURAL},
        {("row", 2): (125, 2)},
    )
    return solve(grid)[2, 2]


def factory():
    first, second = date(2025, 1, 1), date(2025, 1, 2)
    table = table_evidence(
        FACTORY,
        {first: (40, 35, 2, 15), second: (Gap.ERASED,) * 4},
        {("month", 1): ((91, 2), (85, 2), (5, 2), (15, 1))},
    )
    return table.recover()[second]


if __name__ == "__main__":
    amount, counts = balance(), factory()
    if any(f.state != "recovered" for f in (amount, *counts)):
        raise SystemExit("incomplete recovery")
    print("Synthetic balance in cents", amount.value)
    print("Synthetic factory", tuple(f.value for f in counts))
