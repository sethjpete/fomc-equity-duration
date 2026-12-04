import numpy as np
import pandas as pd

from fomcdur.ext_curve import curve as cv


def _panel(n=200, seed=0, slope_disp=True):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2004-01-01", periods=n, freq="7D")
    s = pd.Series(rng.normal(0, 0.1, n), index=idx)
    d = pd.Series(-0.5 * s.to_numpy() + rng.normal(0, 0.05, n), index=idx)
    DL = np.linspace(2, 12, 10)
    Sl = np.linspace(-20, 20, 10) if slope_disp else np.zeros(10)
    r = pd.DataFrame({p: -DL[p] * s * 0.01 + Sl[p] * d * 0.01 + rng.normal(0, 0.0005, n)
                      for p in range(10)})
    return r, s, d, DL, Sl


def test_loadings_recover_truth():
    r, s, d, DL, Sl = _panel()
    L = cv.loadings(r, s, d)
    assert np.allclose(L["D_L"], DL, atol=0.5)
    assert np.allclose(L["S"], Sl, atol=1.0)


def test_curve_weights_neutral():
    L = pd.DataFrame({"D_L": [1.0, 5, 9, 3, 7], "S": [2.0, -1, 4, 0.5, -3]})
    w = cv.curve_weights(L)
    assert abs(w.sum()) < 1e-12
    assert abs(w @ L["D_L"]) < 1e-12
    assert w @ L["S"] > 0
    assert np.isclose(w.abs().sum(), 2.0)


def test_permutation_and_split_half():
    r, s, d, *_ = _panel()
    mkt = r.mean(axis=1)
    assert cv.equal_slope_test(r, mkt, s, d, n_perm=200)["p_perm"] < 0.01
    assert cv.split_half(r, s, d)["spearman_brown"] > 0.9
    r0, s0, d0, *_ = _panel(slope_disp=False, seed=1)
    assert cv.equal_slope_test(r0, r0.mean(axis=1), s0, d0, n_perm=200)["p_perm"] > 0.01


def test_realtime_weights_use_past_only():
    r, s, d, *_ = _panel(n=40)
    W = cv.realtime_weights(r, s, d, min_past=24)
    t = min(W)
    assert t == s.index[24]
    r2 = r.copy()
    r2.loc[t:] = 99.0  # changing the meeting itself and later must not move its weights
    assert np.allclose(cv.realtime_weights(r2, s, d, min_past=24)[t], W[t])


def test_slope_change_and_position():
    y = pd.DataFrame({"DGS2": [1.0, 1.1, np.nan, 1.0], "DGS10": [2.0, 2.3, np.nan, 2.0]},
                     index=pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06",
                                           "2020-01-07"]))
    c = cv.slope_change(y, pd.DatetimeIndex(["2020-01-03", "2020-01-07"]))
    assert np.allclose(c["dslope"], [0.2, -0.2])
    assert list(cv.position(pd.Series([0.1, -0.2, 0.0])).fillna(0)) == [1, -1, 0]
