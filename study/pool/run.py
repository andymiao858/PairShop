"""Linux-only measurement runner. Run in full author study layout."""

from pathlib import Path
import sys, os, time, json, subprocess, shutil, csv, random, hashlib, itertools, resource
import numpy as np
import pairshop as ps

here = Path(__file__).resolve().parent
base = here.parent
root = base.parent
out = here / "measurements"


def records(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def read(p):
    return json.loads(p.read_bytes())


def write(p, rows):
    tmp = p.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tmp.replace(p)


def identity(name):
    return next(
        v["canonical"]
        for v in records(root / "04_Datasets/provenance.csv")
        if v["case"] == name
    )


meta = {
    (x["case"], float(x["rho"])): x for x in records(base / "summary/fixed_choice.csv")
}


def shop(name):
    return read(root / "04_Datasets/pairs" / f"{name}.json")["instance"]


def plans(case, data, seeds):
    return [
        ps.validate(data, z)
        for seed in seeds
        for z in read(base / "results" / case / f"plans_{seed}.json")
    ]


def key(p):
    return tuple(sorted(p.rows.items()))


def pool(case, rho, size):
    data = shop(case)
    raw = (
        plans(case, data, [17, 73, 149])
        if size == 36
        else ps.portfolio(data, size=128, seed=617)
    )
    assert len(raw) == size
    ids = list(dict.fromkeys(map(key, raw)))
    P = [raw[list(map(key, raw)).index(i)] for i in ids]
    # IDs are stable hashes of the machine and time rows, in first appearance order.
    hashes = [ps.digest(k)[:20] for k in ids]
    assert len(P) >= 2 and len(P) == len(set(hashes))
    d = float(meta[case, rho]["deadline_early"])
    n = 4096 if size == 36 else 2048
    pairs = list(itertools.combinations(range(len(P)), 2))
    moved = [
        sum(P[i].rows[z][0] != P[j].rows[z][0] for z in P[i].rows) for i, j in pairs
    ]
    rows = []
    for mode in ["option", "operation"] if size == 36 else ["option"]:
        Y = ps.evaluate_pool(P, n=n, seed=62161, cv=0.2, rho=rho, coupling=mode)
        assert np.all(Y["floor"] >= Y["early"])
        for rule, x in Y.items():
            for k, a in enumerate(ps.pair_counts(x, d)):
                i, j = pairs[k]
                assert (a["i"], a["j"]) == (i, j)
                rows.append(
                    dict(
                        case=case,
                        raw=size,
                        unique=len(P),
                        ops=len(ids[0]),
                        rho=rho,
                        rule=rule,
                        mode=mode,
                        deadline=d,
                        i=i,
                        j=j,
                        hash_i=hashes[i],
                        hash_j=hashes[j],
                        moved=moved[k],
                        n=n,
                        both=a["both"],
                        rescued=a["rescued"],
                        new_misses=a["new_misses"],
                        neither=a["neither"],
                    )
                )
    return rows


def bench(case, n, rep):
    data = shop(case)
    P = plans(case, data, [17])
    assert len(P) == 12
    keys = list(itertools.combinations(range(len(P)), 2))
    d = float(meta[case, 0.5]["deadline_early"])

    def measure(arm):
        t = time.perf_counter()
        if arm == "cached":
            z = ps.evaluate_pool(P, n=n, seed=171)
            v = [[a for a in ps.pair_counts(z[r], d)] for r in ["early", "floor"]]
        else:

            def sample(pl):
                return list(
                    ps.durations(pl, n=n, seed=[P[0].identity, 171], stream="pool")
                )

            tables = sample(P) if arm == "draws" else None
            v = [[], []]
            for i, j in keys:
                q = ps.compare(
                    P[i], P[j], tables if tables is not None else sample([P[i], P[j]])
                )
                for l, r in enumerate(["early", "floor"]):
                    v[l].append(
                        dict(i=i, j=j, **ps.counts(q[r + "_A"], q[r + "_B"], d))
                    )
        dt = time.perf_counter() - t
        return dt, ps.digest(v)

    order = ["naive", "draws", "cached"]
    random.Random(identity(case) + str(n)).shuffle(order)
    order = order[rep:] + order[:rep]
    rows = []
    for slot, arm in enumerate(order):
        elapsed, h = measure(arm)
        rows.append(
            dict(
                case=case,
                ops=len(P[0].rows),
                n=n,
                rep=rep,
                slot=slot,
                arm=arm,
                seconds=elapsed,
                identity=h,
            )
        )
    assert len({x["identity"] for x in rows}) == 1
    return rows


def jobs():
    tasks = [("pool", name, rho, 36) for name, rho in meta]
    for ops in [50, 200, 300, 800]:
        names = sorted(
            [
                k
                for (k, r), q in meta.items()
                if r == 0.5
                and q["group_early"] == "generated"
                and int(q["ops_early"]) == ops
            ],
            key=identity,
        )
        assert len(names) == 12
        if ops == 800:
            tasks.extend(("pool", k, 0.5, 128) for k in names)
        tasks.extend(
            ("bench", k, n, r) for k in names[:3] for n in (512, 2048) for r in range(3)
        )
    assert len(tasks) == 204
    random.Random(6528).shuffle(tasks)
    return tasks


def run(job):
    f = out / ("-".join(map(str, job)) + ".csv")
    if f.exists():
        return
    write(f, {"pool": pool, "bench": bench}[job[0]](*job[1:]))


def cpu():
    a = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    return sum(a), a[3] + a[4]


def batch(workers, reserve):
    out.mkdir(exist_ok=True)
    queue = jobs()
    cpus = sorted(os.sched_getaffinity(0))[:workers]
    live = {}
    old = cpu()
    errors = []
    while live or queue:
        time.sleep(0.25)
        for i, pr in list(live.items()):
            if pr.poll() is not None:
                if pr.returncode:
                    errors.append(pr.args[-1])
                del live[i]
        new = cpu()
        load = 1 - (new[1] - old[1]) / max(1, new[0] - old[0])
        old = new
        free = shutil.disk_usage(here).free / 2**30
        cap = min(len(cpus), max(0, len(live) + int((0.55 - load) * os.cpu_count())))
        if free < reserve:
            raise RuntimeError("disk reserve")
        for i in cpus:
            if len(live) >= cap or not queue:
                break
            if i not in live:
                live[i] = subprocess.Popen(
                    [
                        "taskset",
                        "-c",
                        str(i),
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "one",
                        json.dumps(queue.pop()),
                    ]
                )
        print(
            round(load * 100, 2),
            round(free, 2),
            len(live),
            len(queue),
            len(errors),
            flush=True,
        )
    if errors:
        raise RuntimeError(errors)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        out.mkdir(exist_ok=True)
        run(json.loads(sys.argv[2]))
    elif sys.argv[1] == "all":
        batch(int(sys.argv[2]), float(sys.argv[3]))
    else:
        raise ValueError("expected one or all")
