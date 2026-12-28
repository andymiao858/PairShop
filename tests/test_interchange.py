from pathlib import Path
import pytest
import json
import numpy as np
from pairshop import (
    read_plan,
    instance,
    validate,
    load_draws,
    replay,
    durations,
    compare,
    AuditError,
)
from pairshop.__main__ import main

F = Path(__file__).resolve().parents[1] / "examples"


def test_exchange(tmp_path):
    model = instance(F / "tiny.fjs")
    plan = read_plan(F / "A.csv")
    for name, object_ in [("case", model), ("plan", plan)]:
        (tmp_path / (name + ".json")).write_text(json.dumps(object_), encoding="utf8")
    a = validate(instance(tmp_path / "case.json"), read_plan(tmp_path / "plan.json"))
    out = replay(a, load_draws(F / "draws.csv"), trace=True)
    assert list(out[1]) == [6, 6, 8, 11]


def test_error_cli(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv", ["pairshop", "validate", str(F / "tiny.fjs"), str(F / "bad.csv")]
    )
    assert main() == 2 and json.loads(capsys.readouterr().err)["code"] == "overlap"


def test_ids():
    x = {"operations": [dict(operation=31, machine=29, duration=1)], "precedences": []}
    v = validate(x, [dict(operation=31, machine=29, start=4, end=5)])
    t = next(durations([v], 4, cv=0))
    assert np.all(replay(v, t) == 1) and np.all(replay(v, t, "floor") == 5)
    b = validate(instance(F / "tiny.fjs"), read_plan(F / "B.csv"))
    with pytest.raises(AuditError):
        compare(v, b, [t])


def test_parser(tmp_path):
    f = tmp_path / "invalid.fjs"
    f.write_text("1 1\\n1 1 2 4\\n".replace("\\n", "\n"))
    with pytest.raises(AuditError, match="machine"):
        instance(f)
