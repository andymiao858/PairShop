"""Run in a full working copy or on the public aggregate ledgers."""

from pathlib import Path
import pandas as pd, numpy as np

root = Path(__file__).resolve().parent


def load(k, n):
    folder = root / "measurements"
    if folder.exists():
        fs = sorted(folder.glob(k + "-*.csv"))
        assert len(fs) == n
        x = pd.concat([pd.read_csv(p) for p in fs], ignore_index=True)
        x.to_csv(
            root / (k + ".csv.gz"),
            index=False,
            compression={"method": "gzip", "mtime": 0},
        )
        return x
    return pd.read_csv(root / (k + ".csv.gz"))


x = load("pool", 132)
b = load("bench", 72)
assert (x.both + x.neither + x.rescued + x.new_misses == x.n).all()
assert (x.i < x.j).all()
g = ["raw", "case", "ops", "unique", "n", "rho", "rule", "mode"]
assert not x.duplicated(g + ["i", "j"]).any()
m = x.groupby(g).size().reset_index(name="pairs")
assert len(m) == 504 and (m.pairs == m.unique * (m.unique - 1) // 2).all()
assert x.groupby(["case", "raw", "i"]).hash_i.nunique().max() == 1
x["a"] = (x.both + x.new_misses) / x.n
x["b"] = (x.both + x.rescued) / x.n
x["switch"] = 100 * (x.rescued + x.new_misses) / x.n
x["absolute"] = 100 * (x.rescued - x.new_misses).abs() / x.n
x["cancellation"] = x.switch - x.absolute
x["shuffled"] = 100 * (x.a + x.b - 2 * x.a * x.b)
x["near"] = (x.absolute < 1).astype(int)
x["hidden"] = ((x.absolute < 1) & (x.switch > 10)).astype(int)
x["share"] = 1 - x.moved / x.ops
x["changed_routes"] = (x.moved > 0).astype(int)
x["group"] = np.select(
    [x.moved == 0, x.share >= 0.5], ["fixed", "shared"], default="low"
)


def summarize(z, by):
    return z.groupby(by, as_index=False).agg(
        pairs=("i", "size"),
        switch=("switch", "mean"),
        absolute=("absolute", "mean"),
        cancellation=("cancellation", "mean"),
        shuffled=("shuffled", "mean"),
        near=("near", "sum"),
        hidden=("hidden", "sum"),
        rerouted=("changed_routes", "mean"),
    )


u = summarize(x, g)
u.to_csv(root / "instances.csv", index=False)
z = summarize(x[x.raw == 36], g + ["group"])
z.to_csv(root / "routing.csv", index=False)
print("Input pairs, differing rows", len(x))
print(
    u.groupby(["raw", "rho", "rule", "mode"])
    .agg(
        {
            "case": "size",
            "pairs": "sum",
            "unique": "sum",
            "switch": "mean",
            "absolute": "mean",
            "shuffled": "mean",
            "near": "sum",
            "hidden": "sum",
        }
    )
    .round(3)
    .to_string()
)
print(
    z.query("rho==0.5 and rule=='early'")
    .groupby(["group", "mode"])
    .agg(
        {
            "case": "size",
            "pairs": "sum",
            "switch": "mean",
            "absolute": "mean",
            "shuffled": "mean",
        }
    )
    .round(3)
)
p = u.query("raw==36").pivot(
    index=["case", "rho", "rule"], columns="mode", values="switch"
)
print(
    "option minus operation",
    (p.option - p.operation).groupby(["rho", "rule"]).describe().round(3),
)
assert len(b) == 216 and b.seconds.min() > 0
t = b.pivot(
    index=["case", "ops", "n", "rep"], columns="arm", values="seconds"
).reset_index()
assert len(t) == 72 and not t.isna().any().any()
assert (b.groupby(["case", "n", "rep"]).identity.nunique() == 1).all()
assert b.groupby(["case", "n", "arm"]).slot.nunique().min() == 3
t["reuse_draws"] = t.naive / t.draws
t["reuse_replay"] = t.draws / t.cached
t["total"] = t.naive / t.cached
t.to_csv(root / "timings.csv", index=False)
print(t.groupby(["ops", "n"]).median(numeric_only=True).round(4).to_string())
print(t.groupby("n").median(numeric_only=True).round(4).to_string())
print("max n", m.groupby("raw").unique.describe())
print("simultaneous denominator", u.query('raw==128 and rule=="early"').pairs.sum())
