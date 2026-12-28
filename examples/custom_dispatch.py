"""A custom ready-list dispatcher that never calls the PairShop constructor."""

from pathlib import Path
import sys
import pairshop as ps


def dispatch(shop, longest=False):
    modes = {}
    for v in shop["operations"]:
        modes.setdefault(v["operation"], []).append((v["duration"], v["machine"]))
    parents = {i: [] for i in modes}
    for e in shop["precedences"]:
        parents[e["after"]].append(e["before"])
    finish, free, rows = {}, {}, []
    while len(rows) < len(modes):
        available = [
            i for i in modes if i not in finish and all(j in finish for j in parents[i])
        ]
        if not available:
            raise ValueError("no ready operation")
        # Choose by the fastest eligible duration. On ties use input identifiers.
        i = min(available, key=lambda i: ((-1 if longest else 1) * min(modes[i])[0], i))
        release = max((finish[j] for j in parents[i]), default=0)
        end, machine, duration = min(
            (max(release, free.get(m, 0)) + d, m, d) for d, m in modes[i]
        )
        rows.append(dict(operation=i, machine=machine, start=end - duration, end=end))
        finish[i] = free[machine] = end
    return rows


def demo(path):
    shop = ps.instance(Path(__file__).with_name("tiny.fjs"))
    a, b = dispatch(shop), dispatch(shop, longest=True)
    return ps.report(shop, 6, path, a=a, b=b, seed=17, n=2048)


if __name__ == "__main__":
    output = sys.argv[1] if len(sys.argv) > 1 else "dispatch_example"
    print(demo(output)["results"])
