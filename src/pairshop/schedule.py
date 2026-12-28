"""List scheduling and service-level selection. No solver dependencies."""

import csv
import json
import random
from collections import defaultdict
from pathlib import Path

import numpy as np

from .core import (
    digest,
    durations,
    finite,
    integer,
    order,
    replay,
    require,
    validate,
    counts,
)


def portfolio(data, size=12, seed=17):
    """Build a nested sequence of feasible machine assignments and queues."""
    require(integer(size) and size > 0, "size", size)
    opts = defaultdict(dict)
    for r in data["operations"]:
        i, m, d = (r[k] for k in ("operation", "machine", "duration"))
        require(integer(i) and integer(m) and finite(d) and d > 0, "option", i)
        require(m not in opts[i], "duplicate_option", (i, m))
        opts[i][m] = d
    require(opts, "empty", "no operations")
    pred = {i: set() for i in opts}
    succ = {i: set() for i in opts}
    for r in data["precedences"]:
        u, v = r["before"], r["after"]
        require(integer(u) and integer(v) and u in opts and v in opts, "edge", (u, v))
        pred[v].add(u)
        succ[u].add(v)
    tail = {}
    for i in reversed(order(pred)):
        tail[i] = min(opts[i].values()) + max((tail[j] for j in succ[i]), default=0)
    out = []
    for k in range(size):
        rng = random.Random(digest([seed, "build", k]))
        ready = {i for i in opts if not pred[i]}
        mach, end, rows = defaultdict(float), {}, []
        priority = {
            i: tail[i] * (rng.uniform(0.65, 1.35) if k >= 3 else 1)
            for i in sorted(opts)
        }
        while ready:
            moves = []
            for i in sorted(ready):
                release = max((end[u] for u in pred[i]), default=0)
                for m, d in sorted(opts[i].items()):
                    a = max(release, mach[m])
                    b = a + d
                    if k == 0:
                        key = (b, a, i, m)
                    elif k == 1:
                        key = (a, -tail[i], b, i, m)
                    elif k == 2:
                        key = (-tail[i], b, i, m)
                    else:
                        key = (
                            a + d * rng.uniform(0.75, 1.25) - 0.18 * priority[i],
                            b,
                            i,
                            m,
                        )
                    moves.append((key, i, m, a, b))
            _, i, m, a, b = min(moves)
            ready.remove(i)
            end[i] = mach[m] = b
            rows.append(dict(operation=i, machine=m, start=a, end=b))
            ready.update(v for v in succ[i] if pred[v].issubset(end))
        out.append(validate(data, rows))
    return out


def samples(plans, n, seed, cv, rho, stream, rules=("early", "floor")):
    """Each output array has shape (candidates, scenarios)."""
    out = {r: [] for r in rules}
    for t in durations(
        plans, n=n, seed=[plans[0].identity, seed], cv=cv, rho=rho, stream=stream
    ):
        for r in out:
            out[r].append(np.stack([replay(p, t, r) for p in plans]))
    return {r: np.concatenate(a, axis=1) for r, a in out.items()}


def choose(plans, values, deadline):
    """Minimize misses. Break ties by mean, nominal makespan, then list position."""
    require(finite(deadline) and deadline >= 0, "deadline", deadline)
    x = np.asarray(values)
    require(
        x.ndim == 2
        and x.shape[0] == len(plans) > 0
        and x.shape[1] > 0
        and np.isfinite(x).all(),
        "samples",
        x.shape,
    )
    return min(
        range(len(plans)),
        key=lambda i: (
            int((x[i] > deadline).sum()),
            float(x[i].mean()),
            plans[i].makespan,
            i,
        ),
    )


def records(plan):
    return [
        dict(operation=i, machine=m, start=a, end=b)
        for i, (m, a, b) in sorted(plan.rows.items(), key=lambda x: (x[1], x[0]))
    ]


def solve(
    data,
    deadline,
    *,
    size=12,
    seed=17,
    cv=0.2,
    rho=0.5,
    rule="early",
    screen=256,
    n=2048,
    incumbent=None,
):
    """Return a validated timetable and independent comparison with nominal choice."""
    require(rule in ("early", "floor"), "rule", rule)
    plans = portfolio(data, size, seed)
    if incumbent is not None:
        plans.append(validate(data, incumbent))
    baseline = min(range(len(plans)), key=lambda i: plans[i].makespan)
    x = samples(plans, screen, seed, cv, rho, "screen", (rule,))[rule]
    selected = choose(plans, x, deadline)
    ref, final = plans[baseline], plans[selected]
    pair = samples([ref, final], n, seed, cv, rho, "holdout")
    result = dict(
        instance=final.identity,
        seed=seed,
        cv=cv,
        rho=rho,
        rule=rule,
        generated=size,
        supplied=incumbent is not None,
        deadline=deadline,
        screen=screen,
        nominal_index=baseline,
        selected_index=selected,
        nominal_makespan=ref.makespan,
        selected_makespan=final.makespan,
        candidates=[
            dict(
                index=i,
                makespan=p.makespan,
                hits=int((x[i] <= deadline).sum()),
                mean=float(x[i].mean()),
            )
            for i, p in enumerate(plans)
        ],
        holdout={r: counts(*v, deadline) for r, v in pair.items()},
    )
    return final, ref, result


def export(path, final, ref, result):
    dst = Path(path)
    dst.mkdir(parents=True, exist_ok=False)
    for label, plan in (("schedule", final), ("nominal", ref)):
        with (dst / (label + ".csv")).open("w", newline="", encoding="utf8") as f:
            w = csv.DictWriter(f, fieldnames=["operation", "machine", "start", "end"])
            w.writeheader()
            w.writerows(records(plan))
    (dst / "selection.json").write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding="utf8"
    )
