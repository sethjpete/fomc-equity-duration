import numpy as np
import pandas as pd

from fomcdur.extension import chen_extended as ce
from fomcdur.extension.horizon import bootstrap_drift


def test_realtime_mean_uses_only_past():
    idx = pd.date_range("2010-01-01", periods=30, freq="45D")
    pe = pd.DataFrame({1: np.arange(30.0), 2: -np.arange(30.0)}, index=idx)
    out = ce.realtime_mean(pe, min_past=24)
    t = idx[24]
    assert set(out) == set(idx[24:])
    assert out[t][1] == np.mean(np.arange(24.0))  # meetings 0..23 only


def test_legs_and_realized_spread():
    D = pd.Series(np.arange(25.0), index=range(25))
    lg = ce.legs({pd.Timestamp("2020-01-01"): D}, n_leg=10)
    hi, lo = lg[pd.Timestamp("2020-01-01")]
    assert set(hi) == set(range(15, 25)) and set(lo) == set(range(10))
    pe = pd.DataFrame([np.arange(25.0)], index=[pd.Timestamp("2020-01-01")])
    assert ce.realized_spread(pe, lg).iloc[0] == 15.0


def test_realtime_ols_recovers_duration():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2005-01-01", periods=40, freq="45D")
    s = pd.Series(rng.normal(0, 0.05, 40), index=idx)
    r0 = pd.DataFrame({1: -5 * s * 0.01, 2: -1 * s * 0.01})
    out = ce.realtime_ols(r0, s, min_past=24)
    last = out[idx[-1]]
    assert np.isclose(last[1], 5) and np.isclose(last[2], 1)


def test_bootstrap_drift_point():
    rng = np.random.default_rng(1)
    ev = pd.date_range("2005-01-01", periods=60, freq="45D")
    s = pd.Series(rng.normal(0, 0.05, 60), index=ev)
    c0 = -3 * s * 0.01
    c20 = -8 * s * 0.01
    cum = pd.concat({0: c0, 20: c20}, names=["h", "event"]).swaplevel().sort_index()
    out = bootstrap_drift(cum, s, 0, 20, n_boot=50)
    assert np.isclose(out["drift"], 5)


def test_char_fit_recovers_slope():
    rng = np.random.default_rng(2)
    rows = []
    for e in range(50):
        for p in range(20):
            z = rng.normal()
            rows.append({"event": e, "port": p, "z_a": z, "D": 10 + e + 2 * z})
    out = ce.char_fit(pd.DataFrame(rows), ["z_a"])
    assert np.isclose(out["b"]["z_a"], 2)


def test_mde_and_zlb():
    from fomcdur.extension.portfolio_durations import is_zlb
    from fomcdur.stats.power import mde
    assert abs(mde(1.0) - 2.8016) < 1e-3
    idx = pd.to_datetime(["2008-12-16", "2009-01-28", "2016-01-27", "2021-06-16"])
    assert list(is_zlb(idx)) == [False, True, False, True]
