"""The core uses explicit checks, including under python -O."""

import csv
import hashlib
import heapq
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np


class AuditError(ValueError):
    def __init__(self, code, detail):
        self.code = code
        super().__init__(f"{code}: {detail}")


def require(ok, code, detail):
    if not ok:
        raise AuditError(code, detail)


def digest(data):
    blob = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def instance(source):
    """Read a normalized instance or a classic, one-based-machine .fjs file."""
    if isinstance(source, dict):
        return source
    path = Path(source)
    txt = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        data = json.loads(txt)
        if isinstance(data, dict) and "operations" not in data and "instance" in data:
            return data["instance"]
        return data
    lines = [x for x in txt.splitlines() if x.strip()]
    jobs, machines = map(int, lines[0].split()[:2])
    require(jobs > 0 and machines > 0 and len(lines) == jobs + 1, "header", path)
    opts, edges, i = [], [], 0
    for j, line in enumerate(lines[1:]):
        nums = list(map(int, line.split()))
        count, p = nums[0], 1
        require(count > 0, "job", j)
        for k in range(count):
            require(
                p < len(nums) and nums[p] > 0 and p + 2 * nums[p] < len(nums),
                "alternatives",
                j,
            )
            n = nums[p]
            p += 1
            for _ in range(n):
                m, d = nums[p : p + 2]
                require(1 <= m <= machines, "machine", m)
                opts.append(dict(operation=i, machine=m - 1, duration=d))
                p += 2
            if k:
                edges.append(dict(before=i - 1, after=i))
            i += 1
        require(p == len(nums), "extra_tokens", j)
    return dict(operations=opts, precedences=edges)


def read_plan(path):
    path = Path(path)
    if path.suffix.lower() == ".json":
        return json.loads(path.read_text(encoding="utf-8-sig"))
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [
            dict(
                operation=int(r["operation"]),
                machine=int(r["machine"]),
                start=float(r["start"]),
                end=float(r["end"]),
            )
            for r in csv.DictReader(f)
        ]


def integer(x):
    return type(x) is int and x >= 0


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def order(pred):
    succ = defaultdict(list)
    deg = {i: len(ps) for i, ps in pred.items()}
    for i, ps in pred.items():
        for p in ps:
            succ[p].append(i)
    ready = [i for i, d in deg.items() if not d]
    heapq.heapify(ready)
    out = []
    while ready:
        i = heapq.heappop(ready)
        out.append(i)
        for s in succ[i]:
            deg[s] -= 1
            if deg[s] == 0:
                heapq.heappush(ready, s)
    require(len(out) == len(pred), "cycle", [i for i in deg if deg[i]][:6])
    return out


@dataclass
class Plan:
    rows: dict
    pred: dict
    top: list
    means: dict
    makespan: float
    identity: str


def validate(data, rows, reported=None):
    """Validate before computing any earliest-start schedule. IDs need not be contiguous."""
    opts = {}
    for o in data["operations"]:
        i, m, d = o["operation"], o["machine"], o["duration"]
        require(integer(i) and integer(m) and finite(d) and d > 0, "option", (i, m, d))
        require((i, m) not in opts, "duplicate_option", (i, m))
        opts[i, m] = d
    ids = {i for i, m in opts}
    require(ids, "empty", "instance")
    pred = {i: set() for i in ids}
    for e in data["precedences"]:
        u, v = e["before"], e["after"]
        require(integer(u) and integer(v) and u in ids and v in ids, "edge", (u, v))
        pred[v].add(u)
    identity = digest(
        [sorted(opts.items()), sorted((i, sorted(v)) for i, v in pred.items())]
    )
    times, queues, means = {}, defaultdict(list), {}
    for k, r in enumerate(rows):
        if isinstance(r, dict):
            i, m, a, b = [r[name] for name in ("operation", "machine", "start", "end")]
        else:
            i = k
            m, a, b = r
        require(integer(i) and i in ids, "unknown", i)
        require(i not in times, "duplicate", i)
        require(integer(m) and (i, m) in opts, "eligibility", (i, m))
        require(finite(a) and finite(b) and 0 <= a < b, "time", (i, m, a, b))
        require(
            math.isclose(b - a, opts[i, m], rel_tol=0, abs_tol=1e-9),
            "duration",
            (i, m, a, b),
        )
        times[i] = (m, a, b)
        means[i, m] = opts[i, m]
        queues[m].append((a, b, i))
    require(ids == times.keys(), "missing", sorted(ids - times.keys())[:6])
    order(pred)
    for v, ps in pred.items():
        for u in ps:
            require(times[u][2] <= times[v][1], "precedence", (u, v))
    for m, q in queues.items():
        q.sort()
        for (_, b, i), (a, _, j) in zip(q, q[1:]):
            require(b <= a, "overlap", (m, i, j, b, a))
            pred[j].add(i)
    ms = max(b for m, a, b in times.values())
    if reported is not None:
        require(
            finite(reported) and abs(ms - reported) <= 1e-9, "makespan", (reported, ms)
        )
    return Plan(times, pred, order(pred), means, ms, identity)


def load_draws(path):
    """CSV, one row per operation-machine option, columns operation,machine,s0,s1,..."""
    out = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        n = len(header) - 2
        require(
            n > 0 and header == ["operation", "machine"] + [f"s{k}" for k in range(n)],
            "draw_header",
            header[:4],
        )
        for row in reader:
            key = tuple(map(int, row[:2]))
            require(len(row) == n + 2 and key not in out, "draw_row", key)
            out[key] = np.asarray(row[2:], dtype=float)
    return out


def durations(
    plans,
    n=4096,
    seed=0,
    cv=0.2,
    rho=0.5,
    stream="evaluation",
    batch=512,
    *,
    coupling="option",
):
    """Yield common duration tables. Stream keys match the historical PCG64 protocol."""
    require(integer(n) and n and integer(batch) and batch, "sample_size", (n, batch))
    require(
        finite(cv) and cv >= 0 and finite(rho) and 0 <= rho <= 1, "noise", (cv, rho)
    )
    require(len({p.identity for p in plans}) == 1, "instance", "different instances")
    means = {key: d for p in plans for key, d in p.means.items()}
    rng = lambda *s: np.random.Generator(
        np.random.PCG64(int(digest([seed, float(rho), stream, *s]), 16))
    )
    require(coupling in ("option", "operation"), "coupling", coupling)
    ops = (
        {k: rng("op", *k) for k in means}
        if coupling == "option"
        else {i: rng("shared_op", i) for i, m in means}
    )
    machines = {m: rng("machine", m) for i, m in means}
    sig = math.sqrt(math.log1p(cv**2))
    for offset in range(0, n, batch):
        w = min(batch, n - offset)
        z = {m: g.standard_normal(w) for m, g in machines.items()}
        table = {}
        residuals = (
            {i: g.standard_normal(w) for i, g in ops.items()}
            if coupling == "operation"
            else None
        )
        for i, m in means:
            h = math.sqrt(rho) * z[m] + math.sqrt(1 - rho) * (
                ops[i, m].standard_normal(w) if residuals is None else residuals[i]
            )
            table[i, m] = means[i, m] * np.exp(sig * h - 0.5 * sig**2)
        yield table


def replay(plan, table, rule="early", trace=False):
    """Evaluate one table. With trace return completion vectors indexed by operation."""
    require(rule in ("early", "floor"), "rule", rule)
    done = {}
    width = None
    for i in plan.top:
        m, start, _ = plan.rows[i]
        require((i, m) in table, "no_draw", (i, m))
        d = np.asarray(table[i, m], dtype=float)
        if width is None:
            width = d.size
        require(
            d.ndim == 1
            and d.size == width
            and width > 0
            and np.all(np.isfinite(d))
            and np.all(d > 0),
            "draw",
            (i, m),
        )
        t = np.full(width, start if rule == "floor" else 0.0, dtype=float)
        for j in plan.pred[i]:
            np.maximum(t, done[j], out=t)
        t += d
        require(np.all(np.isfinite(t)), "overflow", i)
        done[i] = t
    return done if trace else np.maximum.reduce(list(done.values()))


def compare(a, b, draws):
    """Return four aligned makespan arrays. Supply an iterator of duration tables."""
    require(a.identity == b.identity, "instance", "different instances")
    out = {k: [] for k in ("early_A", "early_B", "floor_A", "floor_B")}
    for t in draws:
        for key in out:
            out[key].append(replay(a if key.endswith("A") else b, t, key.split("_")[0]))
        require(
            len({len(v[-1]) for v in out.values()}) == 1,
            "draw_count",
            "different widths",
        )
    require(out["early_A"], "empty", "draws")
    return {k: np.concatenate(v) for k, v in out.items()}


def counts(a, b, deadline):
    """Four mutually exclusive cells. Positive changes favor B."""
    require(finite(deadline) and deadline >= 0, "deadline", deadline)
    a, b = np.asarray(a), np.asarray(b)
    require(
        a.ndim == 1
        and a.size
        and a.shape == b.shape
        and np.isfinite(a).all()
        and np.isfinite(b).all(),
        "pairs",
        "invalid",
    )
    x, y = a <= deadline, b <= deadline
    w, l = int((~x & y).sum()), int((x & ~y).sum())
    return dict(
        n=int(a.size),
        both=int((x & y).sum()),
        rescued=w,
        new_misses=l,
        neither=int((~x & ~y).sum()),
        A_pct=100 * float(x.mean()),
        B_pct=100 * float(y.mean()),
        delta_pp=100 * (w - l) / a.size,
    )
