# PairShop 0.4.0

Build flexible job-shop schedules and compare their probability of meeting a batch deadline. Works offline with NumPy. No trained model, licence server or third-party solver is required.

## Compare a candidate pool

Version 0.4.0 adds all-pairs evaluation, alternative shock coupling and an offline empirical completion curve. The two charts of machine queues now share a time axis. Replaying each schedule once per rule lets a new deadline reuse the completion matrices.

    import pairshop as ps
    shop = ps.instance("examples/tiny.fjs")
    plans = ps.portfolio(shop, size=12, seed=17)
    data = ps.evaluate_pool(plans, n=2048, coupling="option")
    for row in ps.pair_counts(data["early"], 8):
        print(row["i"], row["j"], ps.paired_summary(row))

Study users can run python study/pool/analyze.py after installing pandas. This reconstructs the pool and timing summaries using only public count files. See [pool experiment](study/pool/README.md) for denominators and clock boundaries. The earlier study/plot_study.py renders the previous study graphics. See study/pool/plot.py for the new analysis.

## One-command offline report

From the extracted repository install with `python -m pip install .`. Use a new output directory for each command. Open report.html in a browser. No upload or local server is required.

    pairshop report examples/tiny.fjs --deadline 8 --n 2048 --out built_report
    pairshop report examples/tiny.fjs examples/A.csv examples/B.csv --deadline 8 --out audit_report

Without plan files, A is the nominally shortest candidate, B the choice after screening. With two plan files their order defines A and B. The report preserves both machine queues, compares early and booked starts, shows nominal Gantt charts, and filters scenario IDs by outcome. The report directory includes the normalized instance, machine CSVs, scenario table and settings. Keep the folder intact when sharing the report. It contains input and plan information. Treat it as private until cleared for release.

## Optional live solver bridges

Use a separate environment. The tested Linux combination uses Python 3.10, NumPy 2.2.6 and OR-Tools 9.12.4544. Install with `python -m pip install ".[bridges]"`. Both engines are optional. PyJobShop uses one CP-SAT worker. The --seconds limit applies to the solver and does not include setup or validation. A time limit without a solution is reported as an error. JobShopLib requires disjoint chains of operations and equal durations on all eligible machines for each operation. PairShop rejects unsupported inputs. It never replaces different processing times by an average.

    pairshop report examples/tiny.fjs --engine pyjobshop --seconds 5 --deadline 8 --n 2048 --out cp_report
    pairshop report examples/common.fjs --engine jobshoplib --deadline 10 --n 2048 --out js_report
    pairshop report examples/common.fjs --engine available --deadline 10 --n 2048 --out queue_report

With an external engine, A remains the shortest nominal plan from the built-in list. B is the external schedule. The jobshoplib engine uses the default most-work-remaining rule with first eligible machine. The available engine uses the same rule with an earliest-available-machine callback. The quick report is a direct pair, not a ranking of solver families. To compare two outside results use two CSV files as above. See docs/interface.md for native object conversion.

## Generate a machine timetable

From the source directory install with `python -m pip install .` and use a new output folder.

    pairshop solve examples/tiny.fjs --deadline 8 --rule early --size 12 --screen 256 --n 2048 --seed 17 --out build_plan
    pairshop validate examples/tiny.fjs build_plan/schedule.csv
    pairshop solve examples/tiny.fjs examples/A.csv --deadline 8 --rule floor --out with_incumbent

Read build_plan/schedule.csv for the selected machine queues and nominal times, nominal.csv for the shortest nominal candidate, and selection.json for the independent comparison. Identifiers in the CSV start at zero for .fjs inputs. A supplied schedule is one extra candidate. The program compares completed plans and does not edit the incumbent. All jobs are initially available, machines have unit capacity, and tasks run to completion without preemption. No calendars, transfers or setups. Do not dispatch without checking these assumptions.

## Python

    import pairshop as ps
    data = ps.instance("examples/tiny.fjs")
    plan, baseline, report = ps.solve(data, 8, rule="floor")
    print(ps.records(plan), report["holdout"]["floor"])

The first candidate dispatches by earliest completion, the next two use downstream work, and later candidates diversify both decisions. The shortest candidate is chosen by nominal makespan. Selection by on-time count uses fresh labeled streams for screening and reporting. A loss is possible on the independent draws. Individual options on different machines have different shocks. See docs/interface.md for keys and timing conventions. This is heuristic search with no optimality guarantee.

## Compare or audit existing plans



From the unpacked source directory in a new Python 3.12 environment:

    python -m pip install ".[test,plot]"
    python -m pytest tests
    pairshop validate examples/tiny.fjs examples/A.csv --makespan 10
    pairshop compare examples/tiny.fjs examples/A.csv examples/B.csv --deadline 8 --draws examples/draws.csv --plot 1 --out report
    pairshop compare examples/tiny.fjs examples/A.csv examples/B.csv --deadline 7 8 10 --n 4096 --cv 0.2 --rho 0.5 --seed 17 --out simulated

The four deliberately chosen columns in draws.csv are a teaching example. With deadline 8, early execution gives 3 on-time outcomes for A and 2 for B. Planned starts as lower bounds give 0 for A and 2 for B. The summary is report/report.json. Join report/scenarios.csv by scenario number to reproduce the two-by-two tables. Use --plot 1 for the second column. The generated SVG compares planned, early and floor times.

    pairshop validate examples/tiny.fjs examples/bad.csv

This intentionally returns exit code 2 and an overlap between operations 2 and 1 on machine 1. Validation never changes an input. Use a fresh output directory for each invocation. Keep the original units for all times and deadlines.

## API

    from pairshop import instance, read_plan, validate, durations, compare, counts
    shop = instance("examples/tiny.fjs")
    a, b = [validate(shop, read_plan("examples/"+x+".csv")) for x in "AB"]
    x = compare(a, b, durations([a,b], seed=17))
    print(counts(x["early_A"], x["early_B"], 8))

See docs/interface.md for the reproducibility contract and examples/external.py for a small independent PyJobShop input. No network or optimizer is needed after installing the core. NumPy is required. Plotting, tests and external solving are optional.

## Bring your own algorithm

Run python examples/custom_dispatch.py from this folder. The example builds two schedules independently of PairShop, passes the rows to report and exports a Gantt view and paired outcomes. Read docs/interface.md for the input convention. No benchmark download is required.

## Reproduce the analysis

The study directory includes the analysis protocol, a small public results table and checks, and the scripts for replaying the study with separately obtained inputs. Run python study/check_public.py from the repository root. Simulated batches reflect the supplied uncertainty model. Application-specific validation is needed before using the output for production decisions.

## Licence

Copyright (c) 2026 Liu Xinning. Released under the MIT License (LICENSE.txt). Optional libraries and external data remain subject to their own terms. See the [tagged release](https://github.com/andymiao858/PairShop/tree/v0.4.0).
