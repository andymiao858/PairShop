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


def _gantt(plan, name, horizon):
    machines = sorted({v[0] for v in plan.rows.values()})
    height = 34 * len(machines) + 38
    svg = [
        f'<svg viewBox="0 0 990 {height}" role="img" aria-label="{name} nominal machine queues">'
    ]
    for n in range(6):
        x = 62 + 178 * n
        svg.append(
            f'<path d="M{x} 10 V{height - 26}" stroke="#d8e3e6"/><text x="{x}" y="{height - 6}" text-anchor="middle">{horizon * n / 5:.1f}</text>'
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
            x = 62 + 890 * a / horizon
            w = 890 * (b - a) / horizon
            color = [
                "#285c96",
                "#127e83",
                "#754d91",
                "#ba5830",
                "#3c7176",
                "#46567d",
                "#986625",
                "#227c51",
            ][i % 8]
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
    horizon = max(a.makespan, b.makespan)
    parts = []
    for mode, title in [("early", "Early release"), ("floor", "Booked starts")]:
        r = info["results"][mode]
        parts.append(f"""<section id="card-{mode}"><h2>{title}</h2>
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
    charts = "".join(
        f'<div class="chart"><h2>{label} &nbsp; / &nbsp; Nominal finish {p.makespan:g}</h2>{_gantt(p, label, horizon)}</div>'
        for label, p in [("A", a), ("B", b)]
    )
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PairShop | Delivery risk</title><style>
*{box-sizing:border-box}body{margin:0;background:#f0f4f6;color:#173751;font:16px/1.45 Segoe UI,Arial,sans-serif}main{max-width:1080px;margin:auto;padding:24px}
header{padding:24px;background:#15354e;color:white;border-top:6px solid #29b7a1}h1{font-size:32px;margin:6px 0}h2{font-size:19px;margin:0 0 9px}
article,section{background:white;padding:20px;margin:16px 0;border:1px solid #dae4e8}div.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.big{font-size:33px;font-weight:650}.bar,.row{display:flex;justify-content:space-between}.bar{height:16px;margin-bottom:8px}.row{padding:4px 0;border-bottom:1px solid #e5e9ed}
a{color:#05685e}table{width:100%;border-collapse:collapse;text-align:right}th,td{padding:6px;border-bottom:1px solid #dae4e8}small{overflow-wrap:anywhere}
select,button{padding:7px;margin:5px;color:#143d55;background:white;border:1px solid #afc3cc}svg{width:100%;font-size:15px}
@media(max-width:680px){div.grid{display:block}main{padding:8px}article{overflow:auto}}@media print{main{padding:0}section,article{break-inside:avoid}button{display:none}}
body{font:14px/1.35 "Segoe UI",Arial,sans-serif;color:#18334b;background:#eff3f6;font-variant-numeric:tabular-nums}
main{max-width:1340px;padding:18px 28px}header{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border:0;border-radius:10px;background:#122f48;padding:14px 22px}
header strong{letter-spacing:2px;font-size:18px}header strong b{color:#63ddcd}header span{font-size:14px;color:#cfdfed}
h1{font-size:24px;margin:0}h2{font-size:16px}article,section,.chart{padding:14px 18px;margin:0;background:white;border:1px solid #d7e1ea;border-radius:9px}
.summary{display:grid;grid-template-columns:1fr 1fr 1.5fr;gap:12px}section{position:relative}.big{font-size:28px;line-height:1.15;color:#11685f}p{margin:6px 0}
.grid{margin:12px 0}.plans{display:flex;justify-content:space-between;padding:12px 2px;flex-wrap:wrap}.plans span{font-weight:600}.plans a{font-size:13px}
.row{padding:3px 0}.bar{margin-top:10px;height:10px;border-radius:3px;overflow:hidden}#curve{display:block;width:100%;height:auto}svg{display:block}
article{margin-bottom:12px}button,select{border-radius:4px}button:hover{background:#e3f3f1;cursor:pointer}td:first-child,th:first-child{text-align:left}th{background:#eaf0f6}td:last-child{font-weight:600}tr[data-o="rescued"] td:last-child{color:#087467}tr[data-o="new_miss"] td:last-child{color:#b24a31}
@media(max-width:900px){.summary{grid-template-columns:1fr 1fr}.dist{grid-column:1/-1}}
@media(max-width:600px){.summary{display:block}section{margin:8px 0}main{padding:8px}}
</style><main>"""
        + f"""<header><strong><b>▥</b> PAIRSHOP</strong><h1>Delivery risk &nbsp; / &nbsp; Deadline {d:.7g}</h1>
<span>{info["n"]:,} draws &nbsp; · &nbsp; CV {info["cv"]:g} &nbsp; · &nbsp; ρ {info["rho"]:g} &nbsp; · &nbsp; Seed {info["seed"]}</span></header>
<div class="plans"><span>A &nbsp; {info["A"]} &nbsp; &nbsp; / &nbsp; &nbsp; B &nbsp; {info["B"]}</span><a href="scenarios.csv">Download scenario CSV ↓</a></div>
<div class="summary">{"".join(parts)}<section class="dist"><h2 id="curveTitle">On-time probability by deadline</h2><canvas id="curve" width="900" height="396" aria-label="Empirical distribution of completion times"></canvas><small>Dashed line marks the deadline. Change the start rule below.</small></section></div>
<div class="grid">{charts}</div>
<article><h2>Inspect paired outcomes</h2>"""
        + """
<label>Start rule <select id="rule"><option value="early">Early release</option><option value="floor">Booked starts</option></select></label>
<label>Outcome <select id="which"><option value="changed">Changed status</option><option value="rescued">Rescued</option><option value="new_miss">New miss</option><option value="all">All draws</option></select></label>
<button onclick="page--;show()">Previous</button><button onclick="page++;show()">Next</button><small id="status"></small>
<table><thead><tr><th>Draw</th><th>A finish</th><th>B finish</th><th>Outcome</th></tr></thead><tbody id="pairs"></tbody></table>
<noscript>Open scenarios.csv for all paired outcomes.</noscript></article>"""
        + f"""
<article><h2>Reproduction files</h2><p>Positive differences favour B. A rescue means only B succeeds. A new miss means only A succeeds. Early release allows work to start when predecessors finish. Booked starts enforce nominal start times as lower bounds. Operation colours repeat. Hover over bars for IDs and times.</p>
<a href="schedule_A.csv">Machine table A</a> &nbsp; · &nbsp; <a href="schedule_B.csv">Machine table B</a> &nbsp; · &nbsp;
<a href="scenarios.csv">Scenario trace</a> &nbsp; · &nbsp; <a href="report.json">Run settings</a> &nbsp; · &nbsp; <a href="instance.json">Instance</a>
<p>Simulated outcomes under the specified duration model. Reassignment changes option shocks. No service guarantee. Comparisons use unrounded values.</p>
<small>PairShop {info["pairshop"]} &nbsp; · &nbsp; Instance {info["instance"]}</small></article></main>
<script>const draws={json.dumps(trace, allow_nan=False, separators=(",", ":"))};"""
        + """
const by=id=>document.getElementById(id);let page=0;
function plot(col){
const c=by("curve").getContext("2d"), D=DEADLINE_JS;
c.clearRect(0,0,900,396); c.font="24px Segoe UI, sans-serif";
const series=[col,col+1].map(i=>draws.map(x=>x[i]).sort((a,b)=>a-b));
const lo=Math.min(D,series[0][0],series[1][0])*.98,hi=Math.max(D,series[0].at(-1),series[1].at(-1))*1.02;
const X=x=>96+736*(x-lo)/(hi-lo); const Y=y=>336-278*y;
function line(x,y,u,v,color,w){c.beginPath();c.strokeStyle=color;c.lineWidth=w;c.moveTo(x,y);c.lineTo(u,v);c.stroke()}
c.fillStyle="#536c80";c.textAlign="right";
for(let k=0;k<=4;k++){line(96,Y(k/4),832,Y(k/4),"#e1e9ee",2);c.fillText(k*25+"%",85,Y(k/4)+7)}
c.textAlign="center";for(let k=0;k<=4;k++)c.fillText((lo+(hi-lo)*k/4).toFixed(1),96+k*184,375);
series.forEach((a,i)=>{const color=["#305594","#cc572e"][i];line(283+i*205,22,346+i*205,22,color,6);c.fillStyle=color;c.fillText("Plan "+(i?"B":"A"),398+i*205,30);
c.strokeStyle=color;c.lineWidth=4;c.beginPath();c.moveTo(96,Y(0));a.forEach((x,k)=>{c.lineTo(X(x),Y(k/a.length));c.lineTo(X(x),Y((k+1)/a.length))});c.lineTo(832,Y(1));c.stroke()});
c.setLineDash([8,7]);line(X(D),52,X(D),338,"#173751",3);c.setLineDash([]);
by("curveTitle").textContent="On-time probability · "+(col===1?"early release":"booked starts");
}
function show(){let col=by("rule").value==="early"?1:4,q=by("which").value;
plot(col);const filtered=draws.filter(x=>q==="all"||(q==="changed"?["rescued","new_miss"].includes(x[col+2]):q===x[col+2]));
page=Math.max(0,Math.min(page,Math.ceil(filtered.length/10)-1));
by("status").textContent=filtered.length+" draws · page "+(page+1);
by("pairs").innerHTML=filtered.slice(page*10,page*10+10).map(x=>"<tr data-o="+x[col+2]+"><td>"+x[0]+"</td><td>"+x[col].toFixed(3)+"</td><td>"+x[col+1].toFixed(3)+"</td><td>"+x[col+2].replace("_"," ")+"</td></tr>").join("");}
by("which").onchange=by("rule").onchange=()=>{page=0;show()};show();</script></html>""".replace(
            "DEADLINE_JS", json.dumps(float(d))
        )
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
