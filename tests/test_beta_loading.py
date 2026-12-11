"""Synthetic checks for scripts/21_beta_loading.py (market-controlled regression, Shapley)."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_P = Path(__file__).resolve().parents[1] / "scripts" / "21_beta_loading.py"
_spec = importlib.util.spec_from_file_location("beta_loading", _P)
bl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bl)


def _panel(T=400, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2004-01-05", periods=T)
    s = pd.Series(rng.normal(0, 0.1, T), index=idx)          # MPS, pp
    rm = -5 * s * 0.01 + rng.normal(0, 0.002, T)            # market, b_M ~ 5
    gamma = np.array([0.5, 1.0, 1.5])
    dctrl = np.array([2.0, 0.0, -1.0])
    R = (rm.to_numpy()[:, None] * gamma - (s.to_numpy() * 0.01)[:, None] * dctrl
         + rng.normal(0, 0.0005, (T, 3)))
    cols = [1, 2, 3]
    P = {"ret": pd.DataFrame(R, index=idx, columns=cols),
         "beta": pd.DataFrame(np.tile(gamma, (T, 1)), index=idx, columns=cols)}
    for k in ("chen", "chen_nodrf", "chen_blume", "kept"):
        P[k] = pd.DataFrame(1.0, index=idx, columns=cols)
    return P, s, rm, gamma, dctrl


def test_controlled_regression_recovers_and_identity_holds():
    P, s, rm, gamma, dctrl = _panel()
    M = bl.measures(P, s, rm)
    assert M["dctrl"].to_numpy() == pytest.approx(dctrl, abs=0.2)
    assert M["gamma"].to_numpy() == pytest.approx(gamma, abs=0.05)
    # exact OLS identity: plain b = controlled D + event beta x b_M
    assert M["b"].to_numpy() == pytest.approx(
        (M["dctrl"] + M["gamma"] * M.attrs["b_M"]).to_numpy(), rel=1e-8, abs=1e-8)


def test_shapley_shares_add_up():
    rng = np.random.default_rng(1)
    n = 500
    g = {"a": pd.DataFrame(rng.normal(size=(n, 2))), "b": pd.DataFrame(rng.normal(size=(n, 1)))}
    y = pd.Series(g["a"][0] + 0.5 * g["b"][0] + rng.normal(size=n))
    r = bl.shapley(y, g)
    assert r["a"] + r["b"] == pytest.approx(r["total"])
    assert r["a"] > r["b"] > 0
