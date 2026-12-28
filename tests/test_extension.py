from pathlib import Path
import runpy
import json
import pytest
import pairshop as ps


def test_exchange(tmp_path):
    demo = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "examples/custom_dispatch.py")
    )
    example = tmp_path / "audit"
    record = demo["demo"](example)
    assert json.loads((example / "report.json").read_text()) == record
    data = ps.instance(example / "instance.json")
    a, b = [ps.read_plan(example / f"schedule_{letter}.csv") for letter in "AB"]
    assert a != b
    assert all(len(ps.validate(data, v).rows) == 3 for v in (a, b))
    for result in record["results"].values():
        v = ps.paired_summary(result)
        assert v["changed_pct"] == result["switch_pct"]
        assert v["cancelled_pct"] == pytest.approx(
            v["changed_pct"] - abs(result["delta_pp"])
        )


def test_hand_check():
    info = ps.paired_summary(
        dict(both=865, rescued=166, new_misses=163, neither=854, n=2048)
    )
    assert info["net_pp"] == 300 / 2048
    assert info["cancelled_pct"] == 32600 / 2048
    assert info["se_pp"] == pytest.approx(0.8858723589)


def test_invalid_summary():
    with pytest.raises(ps.AuditError):
        ps.paired_summary(dict(both=1, rescued=0, new_misses=0, neither=0, n=2))
    assert (
        ps.paired_summary(dict(both=1, rescued=0, new_misses=0, neither=0, n=1))[
            "se_pp"
        ]
        is None
    )
