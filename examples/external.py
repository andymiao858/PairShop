"""Optional demonstration. Install pyjobshop==0.0.9 first. Run from package root."""

import json
from pathlib import Path
import pyjobshop
from pairshop import instance, validate, read_plan, compare, counts, durations

shop = instance("examples/tiny.fjs")
model = pyjobshop.Model()
m = [model.add_machine() for _ in range(2)]
ops = [model.add_task() for _ in range(3)]
for option in shop["operations"]:
    model.add_mode(ops[option["operation"]], m[option["machine"]], option["duration"])
model.add_end_before_start(ops[0], ops[1])
model.set_objective(weight_makespan=1)
result = model.solve(time_limit=5, num_workers=1, display=False, random_seed=17)
rows = [
    dict(operation=i, machine=int(r.resources[0]), start=int(r.start), end=int(r.end))
    for i, r in enumerate(result.best.tasks)
]
a = validate(shop, read_plan("examples/A.csv"))
b = validate(shop, rows, float(result.objective))
Path("external_plan.json").write_text(json.dumps(rows), encoding="utf8")
x = compare(a, b, durations([a, b], seed=17))
for rule in ["early", "floor"]:
    print(rule, counts(x[rule + "_A"], x[rule + "_B"], 8))
