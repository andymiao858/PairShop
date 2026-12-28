from pathlib import Path
import json
import numpy as np
import pytest
from pairshop import *
from pairshop.__main__ import main

F = Path(__file__).resolve().parents[1] / "examples"
I = instance(F / "tiny.fjs")
A, B = [validate(I, read_plan(F / (k + ".csv"))) for k in "AB"]
T = load_draws(F / "draws.csv")


def test_hand():
    x = compare(A, B, [T])
    assert x["early_A"].tolist() == [6, 6, 8, 11]
    assert x["floor_A"].tolist() == [10, 10, 11, 13]
    assert x["early_B"].tolist() == x["floor_B"].tolist() == [7, 9, 9, 8]
    assert counts(x["early_A"], x["early_B"], 8)["delta_pp"] == -25
    assert counts(x["floor_A"], x["floor_B"], 8)["delta_pp"] == 50


@pytest.mark.parametrize(
    "err,rows",
    [
        ("overlap", read_plan(F / "bad.csv")),
        ("missing", [[0, 0, 3]]),
        ("unknown", [[0, 0, 3], [0, 3, 7], [1, 0, 4], [1, 0, 4]]),
        ("duplicate", read_plan(F / "A.csv") * 2),
        ("eligibility", [[1, 0, 3]]),
        ("time", [[0, -1, 2]]),
        ("time", [[0, 0, float("nan")]]),
        ("duration", [[0, 0, 7]]),
        ("precedence", [[0, 0, 3], [0, 2, 6], [1, 0, 4]]),
    ],
)
def test_errors(err, rows):
    with pytest.raises(AuditError, match=err):
        validate(I, rows)


def test_extra():
    with pytest.raises(AuditError, match="cycle"):
        validate(
            dict(I, precedences=[dict(before=1, after=0), *I["precedences"]]),
            read_plan(F / "A.csv"),
        )
    with pytest.raises(AuditError, match="makespan"):
        validate(I, read_plan(F / "A.csv"), 9)
    with pytest.raises(AuditError, match="no_draw"):
        replay(A, {})
    with pytest.raises(AuditError, match="draw"):
        replay(A, {k: -v for k, v in T.items()})
    with pytest.raises(AuditError, match="noise"):
        list(durations([A], rho=2))


@pytest.mark.parametrize("rho", [0.0, 0.5, 1.0])
def test_pairing(rho):
    x = compare(A, B, durations([A, B], 99, rho=rho, batch=19))
    y = compare(B, A, durations([B, A], 99, rho=rho, batch=30))
    for r in ["early", "floor"]:
        a, b = x[r + "_A"], x[r + "_B"]
        assert np.array_equal(a, y[r + "_B"]) and np.array_equal(b, y[r + "_A"])
        z = counts(a, b, 8)
        assert z["rescued"] == counts(b, a, 8)["new_misses"]
        assert z["delta_pp"] == -counts(b, a, 8)["delta_pp"]
        assert sum(z[k] for k in ["both", "neither", "rescued", "new_misses"]) == 99
        assert counts(a, a, 8)["new_misses"] == 0
    assert np.all(x["early_A"] <= x["floor_A"])


def test_zero_and_order():
    c = validate(I, read_plan(F / "A.csv")[::-1])
    z = compare(A, c, durations([A, c], 5, cv=0))
    for k, v in z.items():
        assert np.all(v == (6 if k.startswith("early") else 10))


def test_cli(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "sys.argv",
        [
            "pairshop",
            "compare",
            str(F / "tiny.fjs"),
            str(F / "A.csv"),
            str(F / "B.csv"),
            "--deadline",
            "8",
            "--draws",
            str(F / "draws.csv"),
            "--out",
            str(tmp_path),
        ],
    )
    assert main() is None
    assert (
        json.loads((tmp_path / "report.json").read_text())["results"][0]["new_misses"]
        == 2
    )
