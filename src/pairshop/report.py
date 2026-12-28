"""Offline reports for generated, imported or user-supplied timetables."""

import csv
import html
import json
from pathlib import Path
import platform
import tempfile
import numpy as np
from .core import counts, digest, finite, integer, require, validate
from .schedule import portfolio, records, samples, choose
from .bridges import jobshoplib_plan, pyjobshop_plan


def cell(a, b):
    return ("neither", "rescued", "new_miss", "both")[2 * int(a) + int(b)]


def _gantt(plan, name):
    machines = sorted({v[0] for v in plan.rows.values()})
    height = 34 * len(machines) + 38
    svg = [
        f'<svg viewBox="0 0 990 {height}" role="img" aria-label="{name} nominal machine queues">'
    ]
    for n in range(6):
        x = 62 + 178 * n
        svg.append(
            f'<path d="M{x} 10 V{height - 26}" stroke="#d8e3e6"/><text x="{x}" y="{height - 6}" text-anchor="middle">{plan.makespan * n / 5:.1f}</text>'
        )
    for j, m in enumerate(machines):
        y = 34 * j + 10
        svg.append(f'<text x="5" y="{y + 18}">M{m}</text>')
        for k, (i, (u, a, b)) in enumerate(
            sorted(
                ((i, r) for i, r in plan.rows.items() if r[0] == m),
                key=lambda q: q[1][1],
            )
        ):
            x = 62 + 890 * a / plan.makespan
            w = 890 * (b - a) / plan.makespan
            color = ["#164362", "#00796f", "#48578a", "#27779b"][k % 4]
            svg.append(
                f'<rect x="{x:.3f}" y="{y}" width="{w:.3f}" height="25" fill="{color}" stroke="white" stroke-width=".5"><title>Operation {i} | M{m} | {a:g} to {b:g}</title></rect>'
            )
            if w > len(str(i)) * 9 + 8:
                svg.append(
                    f'<text x="{x + w / 2:.2f}" y="{y + 17}" text-anchor="middle" fill="white">{i}</text>'
                )
    return "".join(svg) + "</svg>"


def _document(info, a, b, trace):
    d = info["deadline"]
    parts = []
    for mode, title in [("early", "Early release"), ("floor", "Booked starts")]:
        r = info["results"][mode]
        parts.append(f"""<section><h2>{title}</h2>
        <span class="big">{r["delta_pp"]:+.2f} pp</span>
        <p>A &nbsp; {r["A_pct"]:.2f}% &nbsp; → &nbsp; B &nbsp; {r["B_pct"]:.2f}% on time</p>""")
        bars = [
            ("both", "Both on time", "#275775"),
            ("rescued", "Rescued", "#08796b"),
            ("new_misses", "New misses", "#af472d"),
            ("neither", "Both late", "#83929b"),
        ]
        parts.append(
            '<div class="bar">'
            + "".join(
                f'<i style="background:{c};width:{100 * r[key] / r["n"]}%"></i>'
                for key, _, c in bars
            )
            + "</div>"
        )
        for key, label, c in bars:
            parts.append(
                f'<div class="row"><span><b style="color:{c}">●</b> {label}</span><b>{r[key]:,}</b></div>'
            )
        parts.append(f"<p>Changed status &nbsp; {r['switch_pct']:.2f}%</p></section>")
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PairShop | Delivery risk</title><style>
*{box-sizing:border-box}body{margin:0;background:#f0f4f6;color:#173751;font:16px/1.45 Segoe UI,Arial,sans-serif}main{max-width:1080px;margin:auto;padding:24px}
header{padding:24px;background:#15354e;color:white;border-top:6px solid #29b7a1}h1{font-size:32px;margin:6px 0}h2{font-size:19px;margin:0 0 9px}
article,section{background:white;padding:20px;margin:16px 0;border:1px solid #dae4e8}div.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.big{font-size:33px;font-weight:650}.bar,.row{display:flex;justify-content:space-between}.bar{height:16px;margin-bottom:8px}.row{padding:4px 0;border-bottom:1px solid #e5e9ed}
a{color:#05685e}table{width:100%;border-collapse:collapse;text-align:right}th,td{padding:6px;border-bottom:1px solid #dae4e8}small{overflow-wrap:anywhere}
select,button{padding:7px;margin:5px;color:#143d55;background:white;border:1px solid #afc3cc}svg{width:100%;font-size:13px}
@media(max-width:680px){div.grid{display:block}main{padding:8px}article{overflow:auto}}@media print{main{padding:0}section,article{break-inside:avoid}button{display:none}}
</style><main>"""
        + f"""<header><strong>PAIRSHOP &nbsp; / &nbsp; DELIVERY RISK</strong><h1>What changes by deadline {d:.7g}?</h1>
{info["n"]:,} paired draws &nbsp; · &nbsp; CV {info["cv"]:g} &nbsp; · &nbsp; log correlation {info["rho"]:g} &nbsp; · &nbsp; seed {info["seed"]}</header>
<p>A &nbsp; {info["A"]} &nbsp; / &nbsp; B &nbsp; {info["B"]}</p><div class="grid">{"".join(parts)}</div>
<p>Positive percentage points favour B. Rescued means only B meets the deadline. A new miss means only A succeeds.
Early release starts work as soon as its predecessors finish. Booked starts impose the original start as a lower bound. Both keep each machine queue fixed.</p>
<article><h2>Inspect paired outcomes</h2>"""
        + """
<label>Start rule <select id="rule"><option value="early">Early release</option><option value="floor">Booked starts</option></select></label>
<label>Outcome <select id="which"><option value="changed">Changed status</option><option value="rescued">Rescued</option><option value="new_miss">New miss</option><option value="all">All draws</option></select></label>
<button onclick="page--;show()">Previous</button><button onclick="page++;show()">Next</button><small id="status"></small>
<table><thead><tr><th>Draw</th><th>A finish</th><th>B finish</th><th>Outcome</th></tr></thead><tbody id="pairs"></tbody></table>
<noscript>Open scenarios.csv for all paired outcomes.</noscript></article>"""
        + "".join(
            f"<article><h2>{label} &nbsp; · &nbsp; Nominal finish {p.makespan:g}</h2>{_gantt(p, label)}</article>"
            for label, p in [("A", a), ("B", b)]
        )
        + f"""
<article><h2>Reproduction files</h2>
<a href="schedule_A.csv">Machine table A</a> &nbsp; · &nbsp; <a href="schedule_B.csv">Machine table B</a> &nbsp; · &nbsp;
<a href="scenarios.csv">Scenario trace</a> &nbsp; · &nbsp; <a href="report.json">Run settings</a> &nbsp; · &nbsp; <a href="instance.json">Instance</a>
<p>Simulated outcomes under the specified duration model. Reassignment changes option shocks. No service guarantee. Comparisons use unrounded values.</p>
<small>PairShop {info["pairshop"]} &nbsp; · &nbsp; Instance {info["instance"]}</small></article></main>
<script>const draws={json.dumps(trace, allow_nan=False, separators=(",", ":"))};"""
        + """
const by=id=>document.getElementById(id);let page=0;
function show(){let col=by("rule").value==="early"?1:4,q=by("which").value;
const filtered=draws.filter(x=>q==="all"||(q==="changed"?["rescued","new_miss"].includes(x[col+2]):q===x[col+2]));
page=Math.max(0,Math.min(page,Math.ceil(filtered.length/10)-1));
by("status").textContent=filtered.length+" draws · page "+(page+1);
by("pairs").innerHTML=filtered.slice(page*10,page*10+10).map(x=>"<tr><td>"+x[0]+"</td><td>"+x[col].toFixed(3)+"</td><td>"+x[col+1].toFixed(3)+"</td><td>"+x[col+2].replace("_"," ")+"</td></tr>").join("");}
by("which").onchange=by("rule").onchange=()=>{page=0;show()};show();</script></html>"""
    )


def report(
    data,
    deadline,
    out,
    *,
    a=None,
    b=None,
    engine="pairshop",
    seed=17,
    cv=0.2,
    rho=0.5,
    n=2048,
    screen=256,
    size=12,
    rule="early",
    seconds=5,
):
    """Create an offline paired report. Pass two lists of timed rows or select an engine."""
    from . import __version__

    require(
        finite(deadline) and deadline >= 0 and integer(seed),
        "settings",
        "deadline or seed",
    )
    require(
        rule in ("early", "floor")
        and engine in ("pairshop", "pyjobshop", "jobshoplib", "available"),
        "settings",
        "rule or engine",
    )
    require((a is None) == (b is None), "pair", "supply both timetables")
    dst = Path(out)
    if dst.exists():
        raise FileExistsError(dst)
    extra = {}
    if a is None:
        plans = portfolio(data, size, seed)
        nominal = min(range(size), key=lambda i: plans[i].makespan)
        pa = plans[nominal]
        la = f"Shortest nominal of {size}"
        extra.update(nominal_index=nominal, size=size)
        if engine == "pairshop":
            x = samples(plans, screen, seed, cv, rho, "screen", (rule,))[rule]
            idx = choose(plans, x, deadline)
            pb = plans[idx]
            extra.update(selected_index=idx, rule=rule, screen=screen)
            lb = "Deadline selection (" + rule + ")"
        elif engine == "pyjobshop":
            pb, status = pyjobshop_plan(data, seconds, seed)
            lb = "PyJobShop · CP-SAT"
            extra.update(status=status, limit_s=seconds)
        else:
            pb, status = jobshoplib_plan(
                data, "mwr" if engine == "jobshoplib" else "available"
            )
            lb = "JobShopLib · most work remaining / " + (
                "first" if engine == "jobshoplib" else "available"
            )
            extra.update(status=status)
    else:
        require(
            engine == "pairshop", "pair", "cannot combine imported plans with an engine"
        )
        pa, pb = validate(data, a), validate(data, b)
        la, lb, engine = "Imported A", "Imported B", "import"
    x = samples([pa, pb], n, seed, cv, rho, "holdout")
    result = {}
    for mode, v in x.items():
        r = counts(v[0], v[1], deadline)
        r["switch_pct"] = 100 * (r["rescued"] + r["new_misses"]) / n
        result[mode] = r
    info = dict(
        pairshop=__version__,
        numpy=np.__version__,
        python=platform.python_version(),
        instance=pa.identity,
        deadline=deadline,
        n=n,
        cv=cv,
        rho=rho,
        seed=seed,
        A=la,
        B=lb,
        engine=engine,
        stream="holdout",
        settings=extra,
        plan_hashes=[digest(records(p)) for p in [pa, pb]],
        nominal=[pa.makespan, pb.makespan],
        results=result,
    )
    trace = []
    for i in range(n):
        row = [i]
        for mode in ("early", "floor"):
            u, v = x[mode][:, i]
            row.extend([float(u), float(v), cell(u <= deadline, v <= deadline)])
        trace.append(row)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        folder = Path(tmp) / "files"
        folder.mkdir()
        for label, p in [("A", pa), ("B", pb)]:
            with (folder / f"schedule_{label}.csv").open(
                "w", newline="", encoding="utf8"
            ) as f:
                w = csv.DictWriter(
                    f, fieldnames=["operation", "machine", "start", "end"]
                )
                w.writeheader()
                w.writerows(records(p))
        with (folder / "scenarios.csv").open("w", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    "draw",
                    "A_early",
                    "B_early",
                    "outcome_early",
                    "A_floor",
                    "B_floor",
                    "outcome_floor",
                ]
            )
            w.writerows(trace)
        (folder / "report.json").write_text(
            json.dumps(info, indent=2, allow_nan=False), encoding="utf8"
        )
        (folder / "instance.json").write_text(
            json.dumps(
                {k: data[k] for k in ["operations", "precedences"]}, allow_nan=False
            ),
            encoding="utf8",
        )
        (folder / "report.html").write_text(
            _document(info, pa, pb, trace), encoding="utf8"
        )
        folder.rename(dst)
    return info
