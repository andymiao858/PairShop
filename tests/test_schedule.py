import json
import pytest
import numpy as np
from pathlib import Path
import pairshop as p
from pairshop.__main__ import main

F = Path(__file__).resolve().parents[1] / "examples"
D = p.instance(F / "tiny.fjs")


def test_nested():
    a = p.portfolio(D, 4)
    b = p.portfolio(D, 12)
    assert [x.rows for x in a] == [x.rows for x in b[:4]]
    assert min(x.makespan for x in b) == 6
    for x in b:
        p.validate(D, p.records(x), x.makespan)


@pytest.mark.parametrize("rule", ["early", "floor"])
def test_output(rule, tmp_path):
    final, ref, r = p.solve(
        D, 8, screen=32, n=91, rule=rule, incumbent=p.read_plan(F / "A.csv")
    )
    assert len(r["candidates"]) == 13
    p.export(tmp_path / "out", final, ref, r)
    assert (
        p.validate(D, p.read_plan(tmp_path / "out" / "schedule.csv")).rows == final.rows
    )
    with pytest.raises(FileExistsError):
        p.export(tmp_path / "out", final, ref, r)
    assert r["holdout"][rule]["n"] == 91
    assert (
        p.solve(D, 8, screen=32, n=1, rule=rule, incumbent=p.read_plan(F / "A.csv"))[
            0
        ].rows
        == final.rows
    )


def test_single_noncontiguous():
    z = {
        "operations": [{"operation": 8, "machine": 19, "duration": 1.5}],
        "precedences": [],
    }
    f, _, r = p.solve(z, 1.5, cv=0, n=12)
    assert f.rows[8] == (19, 0, 1.5) and r["holdout"]["early"]["both"] == 12


def test_cycle():
    with pytest.raises(p.AuditError, match="cycle"):
        p.portfolio(dict(D, precedences=[*D["precedences"], dict(before=1, after=0)]))


def test_selection():
    plans = p.portfolio(D, 2)
    assert p.choose(plans, np.array([[1, 11], [7, 7]]), 8) == 1
    assert p.choose(plans, np.array([[1, 11], [7, 7]]), 4) == 0
    assert p.choose([plans[0]] * 2, np.ones((2, 2)), 1) == 0


def test_solve_cli(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "sys.argv",
        [
            "pairshop",
            "solve",
            str(F / "tiny.fjs"),
            "--deadline",
            "8",
            "--out",
            str(tmp_path / "x"),
        ],
    )
    assert main() is None
    assert (
        json.loads((tmp_path / "x" / "selection.json").read_text())["selected_makespan"]
        == 6
    )


def test_compatible_draws():
    a = p.portfolio(D, 4)
    x = p.samples(a, 99, 17, 0.2, 0.5, "screen")
    y = p.samples(a[::-1], 99, 17, 0.2, 0.5, "screen")
    z = p.samples(a, 99, 17, 0.2, 0.5, "holdout")
    assert np.array_equal(x["early"], y["early"][::-1]) and not np.array_equal(
        x["early"], z["early"]
    )


@pytest.mark.parametrize(
    "kw", [{"screen": 0}, {"size": 0}, {"cv": -1}, {"rule": "bad"}]
)
def test_invalid(kw):
    with pytest.raises(p.AuditError):
        p.solve(D, 8, **kw)
