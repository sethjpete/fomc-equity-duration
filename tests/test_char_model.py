import numpy as np
import pandas as pd
import pytest

from fomcdur.extension import char_model as cm


def _synthetic(T=80, P=30, seed=0):
    """Industry panel where D_p,t = 5 + 2 z_size - 1 z_bm, plus noise."""
    rng = np.random.default_rng(seed)
    events = pd.bdate_range("2004-01-05", periods=T * 30)[::30]
    s = pd.Series(rng.normal(0, 0.1, T), index=events)
    rows = []
    for t in events:
        for p in range(P):
            z = rng.normal(0, 1, 4)
            D = 5 + 2 * z[0] - 1 * z[1]
            rows.append({"event": t, "port": p, "s": s[t],
                         "ret": 0.001 * p - D * s[t] * 0.01 + rng.normal(0, 0.0005),
                         **dict(zip(cm.CHARS, z))})
    return pd.DataFrame(rows), s


def test_fit_recovers_coefficients():
    panel, _ = _synthetic()
    res = cm.fit(panel)
    assert res["b"]["b0"] == pytest.approx(5, abs=0.3)
    assert res["b"]["z_size"] == pytest.approx(2, abs=0.3)
    assert res["b"]["z_bm"] == pytest.approx(-1, abs=0.3)
    assert abs(res["b"]["z_prof"]) < 0.3 and (res["se"] > 0).all()
    assert res["meetings"] == 80


def test_rank_z_and_industry_chars():
    m = pd.Series(pd.Timestamp("2010-01-31"), index=range(4))
    z = cm.rank_z(pd.Series([1.0, 2.0, 3.0, np.nan]), m)
    assert z.iloc[:3].mean() == pytest.approx(0) and z.iloc[:3].std() == pytest.approx(1)
    assert np.isnan(z.iloc[3])
    monthly = pd.DataFrame({"month": m, "ind49": [1, 1, 2, 2], "me": [1.0, 3.0, 2.0, 2.0],
                            "z_size": [1.0, -1.0, 0.5, np.nan], "z_bm": 0.0, "z_prof": 0.0,
                            "z_lev": 0.0})
    zb = cm.industry_chars(monthly)
    assert zb.loc[(pd.Timestamp("2010-01-31"), 1), "z_size"] == pytest.approx(-0.5)
    assert zb.loc[(pd.Timestamp("2010-01-31"), 2), "z_size"] == pytest.approx(0.25)


def test_expanding_fitted_uses_past_meetings_only():
    panel, _ = _synthetic(T=40)
    months = pd.date_range("2004-01-31", periods=60, freq="ME")
    monthly = pd.DataFrame({"month": months, "z_size": 1.0, "z_bm": 0.0, "z_prof": 0.0,
                            "z_lev": 0.0})
    d, coefs = cm.expanding_fitted(panel, monthly, min_events=24)
    first = coefs.index.min()
    assert (panel["event"] <= first).sum() // panel["port"].nunique() >= 24
    assert d[monthly["month"] < first].isna().all()
    assert d.dropna().iloc[-1] == pytest.approx(7, abs=0.4)


def test_trade_signs_and_stats():
    from fomcdur.extension import trade

    ev = pd.to_datetime(["2010-01-27", "2010-03-16", "2010-04-28", "2010-06-23"])
    idx = pd.MultiIndex.from_product([ev, [-1, 0, 5]], names=["event", "h"])
    hi = pd.Series(0.0, index=idx)
    lo = pd.Series(0.0, index=idx)
    # hi gains 2% from the day-0 close to day 5 at every meeting, lo flat
    hi.loc[(slice(None), -1)] = 0.01
    hi.loc[(slice(None), 5)] = 1.01 * 1.02 - 1
    s = pd.Series([-0.1, 0.1, -0.2, 0.0], index=ev)
    r = trade.trade_returns(hi, lo, s, 5, -1)
    assert list(r.round(6)) == [0.02, -0.02, 0.02]  # zero surprise skipped
    st = trade.stats(r)
    assert st["n"] == 3 and st["hit %"] == pytest.approx(200 / 3)


def test_variant_positions_are_real_time():
    from fomcdur.extension import trade

    idx = pd.bdate_range("2004-01-05", periods=40)
    s = pd.Series(np.r_[np.full(20, 0.01), np.full(19, 0.01), 1.0], index=idx)
    p = trade.position(s, "top third")
    assert p.iloc[:16].isna().all() and p.iloc[-1] == -1 and p.iloc[30:39].isna().all()
    sc = trade.position(s, "scaled")
    assert sc.iloc[20] == pytest.approx(-1.0)
    assert (trade.position(s, "sign") == -1).all()


def test_realtime_rank_legs_uses_past_only():
    from fomcdur.extension import trade

    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2004-01-05", periods=60)
    s = pd.Series(rng.normal(0, 0.1, 60), index=idx)
    D = np.arange(30)
    r0 = pd.DataFrame(-np.outer(s, D) * 0.01 + rng.normal(0, 1e-4, (60, 30)), index=idx)
    legs = trade.realtime_rank_legs(r0, s, n_leg=5)
    assert min(legs) == idx[24]
    hi, lo = legs[idx[-1]]
    assert set(hi) == {25, 26, 27, 28, 29} and set(lo) == {0, 1, 2, 3, 4}
