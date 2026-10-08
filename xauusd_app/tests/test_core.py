import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import numpy as np
import pytest

from core import data, indicators as ind, levels as lv, patterns as pt
from core.analysis import analyze
from core.plan import build_plans, lot_size


@pytest.fixture(scope="module")
def frames():
    h4, _ = data.synthetic("H4", 1500)
    m15, _ = data.synthetic("M15", 1500)
    d1, _ = data.synthetic("D1", 400)
    return h4, m15, d1


def test_synthetic_consistent_across_timeframes(frames):
    h4, m15, d1 = frames
    assert h4["close"].iloc[-1] == pytest.approx(m15["close"].iloc[-1]) == pytest.approx(d1["close"].iloc[-1])
    assert (h4["high"] >= h4[["open", "close"]].max(axis=1)).all()
    assert (h4["low"] <= h4[["open", "close"]].min(axis=1)).all()


def test_indicator_ranges(frames):
    d = ind.add_all(frames[0])
    assert d["rsi"].dropna().between(0, 100).all()
    assert (d["atr"].dropna() > 0).all()
    assert d["stoch_k"].dropna().between(0, 100).all()
    assert d["adx"].dropna().between(0, 100).all()
    assert set(d["st_dir"].unique()) <= {-1.0, 1.0}


def test_rsi_extremes():
    up = ind.rsi(__import__("pandas").Series(np.arange(1, 60, dtype=float)))
    assert up.iloc[-1] == 100.0


def test_levels_sides_and_strength(frames):
    d = ind.add_all(frames[0])
    levels, fib = lv.build_levels(d)
    price = d["close"].iloc[-1]
    assert levels
    for L in levels:
        assert 0 <= L.strength <= 10
        assert (L.kind == "support") == (L.price < price)
    assert fib["direction"] in ("up", "down")


def test_market_structure_uptrend():
    import pandas as pd
    x = np.arange(300)
    close = 2000 + x * 0.5 + 8 * np.sin(x / 6)
    df = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1.0})
    assert pt.market_structure(df)["trend"] == 1


def test_plan_geometry(frames):
    h4, m15, d1 = frames
    H, L = analyze(h4, "H4", d1), analyze(m15, "M15", d1)
    res = build_plans(H, L)
    assert res["decision"] in ("AL", "SAT", "BEKLE")
    for key, sign in (("long", 1), ("short", -1)):
        p = res[key]
        assert p is not None
        assert (p.entry - p.stop) * sign > 0, "stop giriş'in doğru tarafında olmalı"
        tps = [(t - p.entry) * sign for t in p.targets]
        assert all(t > 0 for t in tps) and tps == sorted(tps)
        assert 5 <= p.confidence <= 95
        assert p.rr(0) >= 1.0


def test_lot_size():
    r = lot_size(1000, 1, 5)       # 10$ risk, 5$ stop -> 0.02 lot
    assert r["risk_usd"] == pytest.approx(10.0)
    assert r["lot"] == pytest.approx(0.02)
    assert lot_size(1000, 1, 0)["lot"] == 0.0
