import csv
import json
from types import SimpleNamespace
from pathlib import Path

import pytest
import pairshop as ps
from pairshop.__main__ import main
from pairshop.bridges import chains

F = Path(__file__).resolve().parents[1] / "examples"
T = ps.instance(F / "tiny.fjs")
D = {
    "operations": [
        {"operation": i, "machine": m, "duration": k}
        for i, k in [(10, 3), (40, 4), (8, 2)]
        for m in [7, 11]
    ],
    "precedences": [{"before": 10, "after": 40}],
}


def check_dir(d):
    obj = json.loads((d / "report.json").read_bytes())
    for tag in ["A", "B"]:
        ps.validate(
            ps.instance(d / "instance.json"), ps.read_plan(d / f"schedule_{tag}.csv")
        )
    rows = list(csv.DictReader((d / "scenarios.csv").open()))
    assert len(rows) == obj["n"]
    for rule in ("early", "floor"):
        for cell in ("both", "neither", "rescued", "new_miss"):
            n = sum(r["outcome_" + rule] == cell for r in rows)
            assert (
                n == obj["results"][rule]["new_misses" if cell == "new_miss" else cell]
            )
    page = (d / "report.html").read_text(encoding="utf8")
    assert page.count("<svg") == 2 and "http:" not in page and "https:" not in page


@pytest.mark.parametrize("mode", ["early", "floor"])
def test_import(tmp_path, mode):
    p = tmp_path / "out"
    a, b = [ps.read_plan(F / f"{k}.csv") for k in ("A", "B")]
    z = ps.report(T, 8, p, a=a, b=b, n=65, rule=mode)
    assert z["engine"] == "import"
    check_dir(p)
    with pytest.raises(FileExistsError):
        ps.report(T, 8, p)


def test_report_command(tmp_path, monkeypatch):
    p = tmp_path / "new"
    monkeypatch.setattr(
        "sys.argv",
        [
            "pairshop",
            "report",
            str(F / "tiny.fjs"),
            "--deadline",
            "8",
            "--out",
            str(p),
            "--n",
            "9",
        ],
    )
    assert main() is None
    check_dir(p)


def test_wrapper(tmp_path):
    p = tmp_path / "old.json"
    p.write_text(json.dumps(dict(instance=T, A=[])))
    assert ps.instance(p) == T


def test_no_silent_projection():
    with pytest.raises(ps.AuditError, match="unequal_durations"):
        chains(T)
    with pytest.raises(ps.AuditError, match="nonchain"):
        chains(dict(D, precedences=D["precedences"] + [dict(before=10, after=8)]))


def test_malformed_result():
    bad = SimpleNamespace(
        best=SimpleNamespace(tasks=[SimpleNamespace(resources=[7, 8])])
    )
    with pytest.raises(ps.AuditError, match="resource_count"):
        ps.from_pyjobshop(D, bad, [10], [7, 11])


def test_one_plan_fails(tmp_path):
    with pytest.raises(ps.AuditError, match="pair"):
        ps.report(T, 5, tmp_path / "none", a=[])
    assert not (tmp_path / "none").exists()


def test_holdout_matches_solve(tmp_path):
    result = ps.report(D, 6, tmp_path / "out", rule="floor")
    x = ps.solve(D, 6, rule="floor")[2]
    assert result["settings"]["selected_index"] == x["selected_index"]
    for rule in ("early", "floor"):
        assert x["holdout"][rule].items() <= result["results"][rule].items()


@pytest.mark.parametrize("engine", ["pyjobshop", "jobshoplib", "available"])
def test_bridge(tmp_path, engine):
    pytest.importorskip("pyjobshop" if engine == "pyjobshop" else "job_shop_lib")
    p = tmp_path / "out"
    ps.report(D, 8, p, engine=engine, n=31)
    check_dir(p)
    with (p / "schedule_B.csv").open() as h:
        assert {int(r["operation"]) for r in csv.DictReader(h)} == {10, 40, 8}
