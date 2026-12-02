import numpy as np
import pandas as pd

from fomcdur.extension import rate_jumps as rj


def test_jump_days_uses_past_threshold_only():
    idx = pd.bdate_range("2010-01-01", periods=300)
    dy = pd.Series(0.01, index=idx)
    dy.iloc[200] = 0.20
    dy.iloc[250] = -0.30
    j = rj.jump_days(dy, q=0.9, window=100, min_periods=50)
    assert list(j.index) == [idx[200], idx[250]]
    assert j.iloc[1] == -0.30


def test_positions_average_open_jumps():
    days = pd.bdate_range("2010-01-01", periods=10)
    jumps = pd.Series([-0.1, 0.1], index=[days[1], days[2]])  # fall then rise in yields
    p = rj.positions(jumps, days, hold=2)
    assert p[days[1]] == 0  # entered at the jump-day close
    assert p[days[2]] == 1  # only the first jump open: long high duration
    assert p[days[3]] == 0  # +1 and -1 open
    assert p[days[4]] == -1
    assert p[days[5]] == 0


def test_transfer_duration_recovers_slope():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2010-01-01", periods=500)
    dy = pd.Series(rng.normal(0, 0.05, 500), index=idx)
    m = pd.Series(rng.normal(0, 0.01, 500), index=idx)
    r = -8 * dy * 0.01 + 0.5 * m + rng.normal(0, 1e-4, 500)
    out = rj.transfer_duration(r, dy, 0.01, m)
    assert abs(out["D"] - 8) < 0.5 and abs(out["D | mkt"] - 8) < 0.1


def test_legs_and_spread_are_real_time():
    meets = pd.bdate_range("2010-01-01", periods=30, freq="20B")
    s = pd.Series(np.r_[np.ones(15), -np.ones(15)] * 0.1, index=meets)
    r0 = pd.DataFrame({p: -p * s * 0.01 for p in range(1, 21)}, index=meets)
    legs = rj.legs_after_meetings(r0, s, n_leg=2, min_past=24)
    assert min(legs) == meets[23]
    assert legs[meets[23]] == ([19, 20], [1, 2])
    days = pd.bdate_range(meets[23], periods=5)
    daily = pd.DataFrame(1.0, index=days, columns=range(1, 21))
    daily[[19, 20]] = 2.0
    sp = rj.industry_spread(daily, legs)
    assert days[0] not in sp.index  # the meeting day itself uses earlier legs (none)
    assert (sp == 1.0).all()
