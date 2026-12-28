"""Summary of a two-plan table under independent scenario draws."""

import math
from .core import integer, require


def paired_summary(row):
    """Return percentage point change, switch and cancellation percentages, and MC SE."""
    n, both, won, lost, neither = [
        row.get(k) for k in ("n", "both", "rescued", "new_misses", "neither")
    ]
    require(
        all(integer(x) for x in (n, both, won, lost, neither)),
        "counts",
        "nonnegative integers",
    )
    require(n > 0 and n == both + won + lost + neither, "counts", "inconsistent total")
    delta = (won - lost) / n
    changed = (won + lost) / n
    se = math.sqrt(max(0.0, changed - delta**2) / (n - 1)) if n > 1 else None
    return dict(
        net_pp=100 * delta,
        changed_pct=100 * (won + lost) / n,
        cancelled_pct=200 * min(won, lost) / n,
        se_pp=100 * se if se is not None else None,
    )
