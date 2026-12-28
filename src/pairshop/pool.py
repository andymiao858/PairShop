"""Reuse fixed-queue evaluations across candidate pairs."""

from itertools import combinations
import numpy as np
from .core import durations, require, replay, counts, finite


def evaluate_pool(
    plans, *, n=2048, seed=17, cv=0.2, rho=0.5, coupling="option", batch=512
):
    """Return one completion matrix per start rule. Supply validated Plan objects."""
    plans = list(plans)
    require(len(plans) >= 2, "pool_size", len(plans))
    arrays = {rule: [] for rule in ("early", "floor")}
    for table in durations(
        plans,
        n=n,
        seed=[plans[0].identity, seed],
        cv=cv,
        rho=rho,
        stream="pool",
        batch=batch,
        coupling=coupling,
    ):
        for rule in arrays:
            arrays[rule].append(np.stack([replay(p, table, rule) for p in plans]))
    return {k: np.concatenate(v, axis=1) for k, v in arrays.items()}


def pair_counts(matrix, deadline):
    """Yield indexed counts for every unordered row pair in input order."""
    x = np.asarray(matrix, dtype=float)
    require(
        x.ndim == 2 and x.shape[0] >= 2 and x.shape[1] > 0 and np.isfinite(x).all(),
        "pool_shape",
        x.shape,
    )
    require(finite(deadline) and deadline >= 0, "deadline", deadline)
    for i, j in combinations(range(len(x)), 2):
        yield {"i": i, "j": j, **counts(x[i], x[j], deadline)}
