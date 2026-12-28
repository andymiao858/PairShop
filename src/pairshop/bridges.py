"""Adapters for the static subset shared with two optional solvers."""

from collections import defaultdict
from .core import integer, order, require, validate


def structure(data):
    opts = defaultdict(dict)
    for x in data["operations"]:
        i, m, d = x["operation"], x["machine"], x["duration"]
        require(
            integer(i) and integer(m) and integer(d) and d > 0,
            "integer_modes",
            (i, m, d),
        )
        require(m not in opts[i], "duplicate_option", (i, m))
        opts[i][m] = d
    require(opts, "empty", "no operations")
    pred = {i: set() for i in opts}
    for e in data["precedences"]:
        i, j = e["before"], e["after"]
        require(integer(i) and integer(j) and i in pred and j in pred, "edge", (i, j))
        pred[j].add(i)
    order(pred)
    return opts, pred


def chains(data):
    """Fail closed on branching and machine-specific option durations."""
    opts, pred = structure(data)
    nxt = {}
    for j, parents in pred.items():
        require(len(set(opts[j].values())) == 1, "unequal_durations", j)
        require(len(parents) <= 1, "nonchain", j)
        for i in parents:
            require(i not in nxt, "nonchain", i)
            nxt[i] = j
    jobs = []
    for i in sorted(pred):
        if pred[i]:
            continue
        job = [i]
        while job[-1] in nxt:
            job.append(nxt[job[-1]])
        jobs.append(job)
    return opts, jobs


def from_pyjobshop(data, result, task_ids, machine_ids):
    """Import a PyJobShop result. Maps are indexed by native task and resource ID."""
    tasks = result.best.tasks
    require(len(tasks) == len(task_ids), "task_map", len(tasks))
    rows = []
    for k, r in enumerate(tasks):
        require(
            len(r.resources) == 1 and not getattr(r, "absent", False),
            "resource_count",
            k,
        )
        m = int(r.resources[0])
        require(0 <= m < len(machine_ids), "resource_map", m)
        rows.append(
            dict(
                operation=task_ids[k],
                machine=machine_ids[m],
                start=float(r.start),
                end=float(r.end),
            )
        )
    return validate(data, rows)


def from_jobshoplib(data, schedule, task_ids, machine_ids):
    """Map a complete JobShopLib Schedule back to the caller's identifiers."""
    rows = []
    for q in schedule.schedule:
        for r in q:
            i = int(r.operation.operation_id)
            m = int(r.machine_id)
            require(
                0 <= i < len(task_ids) and 0 <= m < len(machine_ids),
                "identifier_map",
                (i, m),
            )
            rows.append(
                dict(
                    operation=task_ids[i],
                    machine=machine_ids[m],
                    start=float(r.start_time),
                    end=float(r.end_time),
                )
            )
    return validate(data, rows)


def pyjobshop_plan(data, seconds=5, seed=17):
    """Generate a static makespan schedule with PyJobShop CP-SAT."""
    import pyjobshop as pj
    from .core import finite

    require(finite(seconds) and seconds > 0, "seconds", seconds)
    opts, pred = structure(data)
    ids = sorted(opts)
    mids = sorted({m for o in opts.values() for m in o})
    model = pj.Model()
    ms = {m: model.add_machine() for m in mids}
    ts = {i: model.add_task() for i in ids}
    for i in ids:
        for m, d in sorted(opts[i].items()):
            model.add_mode(ts[i], ms[m], d)
        for j in sorted(pred[i]):
            model.add_end_before_start(ts[j], ts[i])
    model.set_objective(weight_makespan=1)
    res = model.solve(
        time_limit=seconds, num_workers=1, random_seed=seed, display=False
    )
    status = res.status.name
    require(status in ("FEASIBLE", "OPTIMAL"), "no_solution", status)
    p = from_pyjobshop(data, res, ids, mids)
    require(abs(float(res.objective) - p.makespan) < 1e-9, "objective", status)
    return p, status


def jobshoplib_plan(data, policy="mwr"):
    """Most work remaining with first or earliest available machine."""
    from job_shop_lib import Operation, JobShopInstance
    from job_shop_lib.dispatching.rules import DispatchingRuleSolver

    require(policy in ("mwr", "available"), "policy", policy)
    opts, jobs = chains(data)
    ids = [i for job in jobs for i in job]
    mids = sorted({m for o in opts.values() for m in o})
    mid = {m: j for j, m in enumerate(mids)}
    operations = [
        [
            Operation([mid[m] for m in sorted(opts[i])], next(iter(opts[i].values())))
            for i in job
        ]
        for job in jobs
    ]

    def earliest(dispatcher, op):
        return min(
            op.machines, key=lambda m: (dispatcher.machine_next_available_time[m], m)
        )

    solver = DispatchingRuleSolver(
        machine_chooser="first" if policy == "mwr" else earliest
    )
    schedule = solver.solve(JobShopInstance(jobs=operations))
    p = from_jobshoplib(data, schedule, ids, mids)
    require(p.makespan == schedule.makespan(), "objective", "JobShopLib")
    return p, "COMPLETE"
