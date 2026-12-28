"""Check the study tables from derived observations. Requires only PairShop."""

from pathlib import Path
from collections import defaultdict
from statistics import mean, median
import csv, math, gzip
import pairshop

root = Path(__file__).resolve().parent


def load(name):
    path = root / name
    handle = gzip.open(path, "rt") if name.endswith(".gz") else path.open()
    with handle as fp:
        return list(csv.DictReader(fp))


def check():
    rows = load("all_pairs.csv")
    assert len(rows) == 240
    for rule in ["early", "floor"]:
        eligible = [a for a in rows if a["rule"] == rule]
        assert len(eligible) == 120
        for x in eligible:
            z = pairshop.paired_summary(
                {
                    k: int(x[k])
                    for k in ["n", "both", "rescued", "new_misses", "neither"]
                }
            )
            assert math.isclose(z["cancelled_pct"], float(x["cancel"]))
            assert math.isclose(z["changed_pct"], float(x["switch"]))
            assert math.isclose(z["net_pp"], float(x["net"]))
        changed = [a for a in eligible if a["distinct"] == "True"]
        assert len(changed) == 23
        assert (
            sum(int(a["rescued"]) > 0 and int(a["new_misses"]) > 0 for a in changed)
            == 21
        )
        print(
            rule,
            len(eligible),
            len(changed),
            mean(float(a["switch"]) for a in eligible),
        )
    rows = load("common_full.csv")
    assert len(rows) == 1488
    for policy in ("original", "pooled"):
        for arm in ("pair", "pj", "js", "js_avail"):
            obs = [
                float(x["A_pct"])
                for x in rows
                if x["calibration"] == policy
                and x["arm"] == arm
                and x["rule"] == "early"
            ]
            assert len(obs) == 93
            print(policy, arm, round(mean(obs), 3))
    obs = load("precision_counts.csv.gz")
    assert len(obs) == 25920
    for x in load("precision_summary.csv"):
        n = int(x["n"])
        g = [t for t in obs if int(t["n"]) == n]
        for col, key in [("b", "rmse_p"), ("ind", "rmse_i")]:
            rmse = 100 * math.sqrt(
                mean(
                    (
                        (int(t[col]) - int(t["a"])) / n
                        - (int(t["rb"]) - int(t["ra"])) / int(t["ref_n"])
                    )
                    ** 2
                    for t in g
                )
            )
            assert math.isclose(rmse, float(x[key]))
            print(n, col, round(rmse, 3))
    scale = load("scale_raw.csv")
    assert len(scale) == 252
    v = [t for t in scale if t["n"] == "2048"]
    assert len(v) == 36 and max(float(t["max_error"]) for t in v) == 0
    print(
        "Median scalar/vector wall time ratio",
        median(float(t["scalar_s"]) / float(t["vector_s"]) for t in v),
    )
    print("Saved-observation checks passed")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without optimization so assertions are enabled")
    check()
