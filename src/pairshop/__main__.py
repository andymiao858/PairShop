"""PairShop command line."""

import argparse
import csv
import json
import sys
import platform
import hashlib
from pathlib import Path
import numpy as np
from . import (
    instance,
    read_plan,
    validate,
    durations,
    load_draws,
    replay,
    compare,
    counts,
    __version__,
)


def plot(path, plans, draw, scenario):
    import matplotlib.pyplot as plt

    fig, axs = plt.subplots(2, 3, figsize=(13, 5), layout="constrained")
    for row, p in enumerate(plans):
        for ax, rule in zip(axs[row], ("original", "early", "floor")):
            if rule != "original":
                ends = replay(p, draw, rule, True)
            for i in p.top:
                m, start, end = p.rows[i]
                if rule != "original":
                    end = ends[i][scenario]
                    start = end - draw[i, m][scenario]
                ax.barh(
                    m,
                    end - start,
                    left=start,
                    height=0.65,
                    color=("#16647a", "#d97837")[row],
                    edgecolor="white",
                )
                if len(p.rows) <= 25:
                    ax.text(
                        (start + end) / 2,
                        m,
                        str(i),
                        va="center",
                        ha="center",
                        color="white",
                    )
            ax.set_yticks(sorted({r[0] for r in p.rows.values()}))
            ax.set(title="AB"[row] + " / " + rule, ylabel="Machine", xlabel="Time")
    right = max(a.get_xlim()[1] for a in axs.flat)
    for a in axs.flat:
        a.set_xlim(0, right)
    fig.savefig(path)
    plt.close(fig)


def main():
    cli = argparse.ArgumentParser(prog="pairshop")
    cli.add_argument("command", choices=["validate", "compare", "solve", "report"])
    cli.add_argument("instance")
    cli.add_argument("A", nargs="?")
    cli.add_argument("--size", type=int, default=12)
    cli.add_argument("--screen", type=int, default=256)
    cli.add_argument("--rule", choices=["early", "floor"], default="early")
    cli.add_argument("B", nargs="?")
    cli.add_argument("--deadline", type=float, nargs="+")
    cli.add_argument("--draws")
    cli.add_argument("--seed", type=int, default=17)
    cli.add_argument("--n", type=int, default=4096)
    cli.add_argument("--rho", type=float, default=0.5)
    cli.add_argument("--cv", type=float, default=0.2)
    cli.add_argument("--out", default="report")
    cli.add_argument(
        "--plot", type=int, help="zero-based scenario for an SVG Gantt chart"
    )
    cli.add_argument("--makespan", type=float)
    cli.add_argument(
        "--engine",
        choices=["pairshop", "pyjobshop", "jobshoplib", "available"],
        default="pairshop",
    )
    cli.add_argument("--seconds", type=float, default=5)
    args = cli.parse_args()
    try:
        data = instance(args.instance)
        if args.command == "report":
            from .report import report

            if (
                not args.deadline
                or len(args.deadline) != 1
                or args.draws
                or args.plot is not None
                or args.makespan is not None
            ):
                cli.error("report needs one deadline and modelled durations")
            info = report(
                data,
                args.deadline[0],
                args.out,
                a=read_plan(args.A) if args.A else None,
                b=read_plan(args.B) if args.B else None,
                engine=args.engine,
                seed=args.seed,
                cv=args.cv,
                rho=args.rho,
                n=args.n,
                screen=args.screen,
                size=args.size,
                rule=args.rule,
                seconds=args.seconds,
            )
            print(
                json.dumps(
                    {
                        "report": str(Path(args.out) / "report.html"),
                        "results": info["results"],
                    },
                    indent=2,
                )
            )
            return
        if args.engine != "pairshop":
            cli.error("--engine requires report")
        if args.command == "solve":
            from .schedule import solve, export

            if (
                not args.deadline
                or len(args.deadline) != 1
                or args.B
                or args.draws
                or args.plot is not None
                or args.makespan is not None
            ):
                cli.error("solve takes one deadline and optionally one incumbent CSV")
            result = solve(
                data,
                args.deadline[0],
                size=args.size,
                seed=args.seed,
                cv=args.cv,
                rho=args.rho,
                rule=args.rule,
                screen=args.screen,
                n=args.n,
                incumbent=read_plan(args.A) if args.A else None,
            )
            export(args.out, *result)
            print(json.dumps(result[2], indent=2))
            return
        if not args.A:
            cli.error("a schedule is required")
        a = validate(data, read_plan(args.A), args.makespan)
        if args.command == "validate":
            print(
                json.dumps(
                    dict(valid=True, operations=len(a.rows), makespan=a.makespan)
                )
            )
            return
        if not args.B or not args.deadline:
            cli.error("compare requires B and --deadline")
        b = validate(data, read_plan(args.B))
        ps = [a, b]

        def batches():
            if args.draws:
                yield load_draws(args.draws)
            else:
                yield from durations(ps, args.n, args.seed, args.cv, args.rho)

        x = compare(a, b, batches())
        rows = [
            dict(deadline=d, rule=rule, **counts(x[rule + "_A"], x[rule + "_B"], d))
            for d in args.deadline
            for rule in ("early", "floor")
        ]
        zero = {
            k: float(v[0])
            for k, v in compare(
                a, b, [{k: [d] for p in ps for k, d in p.means.items()}]
            ).items()
        }
        dst = Path(args.out)
        dst.mkdir(exist_ok=True, parents=True)
        if args.plot is not None:
            j = args.plot
            for draw in batches():
                n = len(next(iter(draw.values())))
                if 0 <= j < n:
                    plot(dst / "schedule.svg", ps, draw, j)
                    break
                j -= n
            else:
                raise ValueError("scenario outside table")
        with (dst / "scenarios.csv").open("w", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(["scenario", *x])
            w.writerows((i, *v) for i, v in enumerate(zip(*x.values())))
        meta = dict(
            pairshop=__version__,
            numpy=np.__version__,
            python=platform.python_version(),
            input_sha256={
                k: hashlib.sha256(Path(f).read_bytes()).hexdigest()
                for k, f in [
                    ("instance", args.instance),
                    ("A", args.A),
                    ("B", args.B),
                    ("draws", args.draws),
                ]
                if f
            },
            generation=None
            if args.draws
            else dict(seed=args.seed, n=args.n, cv=args.cv, rho=args.rho),
            nominal=[a.makespan, b.makespan],
            zero=zero,
            metrics={
                k: dict(mean=float(v.mean()), p90=float(np.quantile(v, 0.90)))
                for k, v in x.items()
            },
            results=rows,
        )
        (dst / "report.json").write_text(
            json.dumps(meta, indent=2, allow_nan=False), encoding="utf8"
        )
        print(json.dumps(rows, indent=2))
    except (
        ImportError,
        KeyError,
        ValueError,
        TypeError,
        IndexError,
        OSError,
        StopIteration,
    ) as exc:
        print(
            json.dumps(dict(error=str(exc), code=getattr(exc, "code", "input"))),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
