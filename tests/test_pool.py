from pathlib import Path
import numpy as np
import pairshop as ps
import pytest

D = ps.instance(Path(__file__).resolve().parents[1] / "examples/tiny.fjs")
P = ps.portfolio(D, 5, 17)


@pytest.mark.parametrize("mode", ["operation", "option"])
def test_reuse(mode):
    v = ps.evaluate_pool(P, n=37, batch=11, seed=64, coupling=mode)
    z = ps.evaluate_pool(P[::-1], n=37, batch=37, seed=64, coupling=mode)
    for rule in v:
        np.testing.assert_array_equal(v[rule], z[rule][::-1])
        results = list(ps.pair_counts(v[rule], 7))
        assert len(results) == 10
        for r in results:
            i, j = r["i"], r["j"]
            q = ps.compare(
                P[i],
                P[j],
                ps.durations(
                    [P[i], P[j]],
                    n=37,
                    seed=[P[0].identity, 64],
                    stream="pool",
                    coupling=mode,
                ),
            )
            assert r == dict(i=i, j=j, **ps.counts(q[rule + "_A"], q[rule + "_B"], 7))
    assert np.all(v["early"] <= v["floor"])


def test_shared_residual():
    data = {
        "operations": [
            dict(operation=0, machine=m, duration=3 + 3 * m) for m in range(2)
        ],
        "precedences": [],
    }
    plans = [
        ps.validate(data, [dict(operation=0, machine=m, start=0, end=3 + 3 * m)])
        for m in range(2)
    ]
    a, b = ps.evaluate_pool(plans, n=100, rho=0, coupling="operation")["early"]
    np.testing.assert_array_equal(2 * a, b)
    c, d = ps.evaluate_pool(plans, n=100, rho=0, coupling="option")["early"]
    assert not np.allclose(2 * c, d)
    for rule in ["early", "floor"]:
        x, y = [
            ps.evaluate_pool(plans, n=100, rho=1, coupling=k)[rule]
            for k in ["operation", "option"]
        ]
        np.testing.assert_array_equal(x, y)


def test_repeated():
    v = ps.evaluate_pool([P[0], P[0]], n=32)
    assert next(ps.pair_counts(v["floor"], 7))["delta_pp"] == 0
    with pytest.raises(ps.AuditError):
        ps.evaluate_pool(P, n=1, coupling="invalid")
    with pytest.raises(ps.AuditError):
        ps.evaluate_pool(P[:1])
    with pytest.raises(ps.AuditError):
        list(ps.pair_counts([[1], [np.nan]], 2))
