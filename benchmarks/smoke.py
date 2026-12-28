"""Run after installation, from the source root."""

from pairshop import *
import time

shop = instance("examples/tiny.fjs")
plans = [validate(shop, read_plan("examples/" + x + ".csv")) for x in "AB"]
for n in [256, 1024, 4096]:
    t = time.perf_counter()
    r = compare(*plans, durations(plans, n=n, seed=17))
    print(n, counts(r["early_A"], r["early_B"], 8), time.perf_counter() - t)
