"""Destek/direnç motoru: swing kümeleme, önceki gün/hafta, pivot, fib, yuvarlak seviye, EMA."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class Level:
    price: float
    kind: str            # "support" | "resistance"
    strength: float      # 0-10
    sources: list[str] = field(default_factory=list)
    touches: int = 0

    @property
    def zone(self) -> tuple[float, float]:
        return self._lo, self._hi

    _lo: float = 0.0
    _hi: float = 0.0


def swing_points(df: pd.DataFrame, left: int = 5, right: int = 5):
    """Fractal swing high/low. Döner: (highs, lows) -> [(pozisyon, fiyat)]."""
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    highs, lows = [], []
    for i in range(left, len(df) - right):
        if h[i] == h[i - left : i + right + 1].max() and h[i] > h[i - 1]:
            highs.append((i, float(h[i])))
        if l[i] == l[i - left : i + right + 1].min() and l[i] < l[i - 1]:
            lows.append((i, float(l[i])))
    return highs, lows


def _cluster(points: list[tuple[int, float]], tol: float, n_bars: int):
    """Yakın fiyatlı swingleri kümeler. Döner: [(ortalama, temas, son_pozisyon)]."""
    pts = sorted(points, key=lambda x: x[1])
    clusters: list[list[tuple[int, float]]] = []
    for p in pts:
        if clusters and abs(p[1] - np.mean([q[1] for q in clusters[-1]])) <= tol:
            clusters[-1].append(p)
        else:
            clusters.append([p])
    out = []
    for c in clusters:
        out.append((float(np.mean([q[1] for q in c])), len(c), max(q[0] for q in c)))
    return out


def fibonacci(df: pd.DataFrame, lookback: int = 150):
    """Son büyük swing'e göre fib seviyeleri. Döner: dict(yön, seviyeler)."""
    seg = df.tail(lookback)
    hi_i, lo_i = seg["high"].idxmax(), seg["low"].idxmin()
    hi, lo = float(seg["high"].max()), float(seg["low"].min())
    up_leg = lo_i < hi_i  # önce dip sonra tepe => yükseliş bacağı
    rng = hi - lo
    ratios = [0.236, 0.382, 0.5, 0.618, 0.786]
    if up_leg:
        ret = {r: hi - rng * r for r in ratios}
        ext = {r: hi + rng * (r - 1) for r in (1.272, 1.618)}
    else:
        ret = {r: lo + rng * r for r in ratios}
        ext = {r: lo - rng * (r - 1) for r in (1.272, 1.618)}
    return {"direction": "up" if up_leg else "down", "high": hi, "low": lo, "retracements": ret, "extensions": ext}


def pivot_points(prev: pd.Series):
    """Klasik pivot (önceki gün OHLC)."""
    p = (prev["high"] + prev["low"] + prev["close"]) / 3
    return {
        "P": p,
        "R1": 2 * p - prev["low"], "S1": 2 * p - prev["high"],
        "R2": p + (prev["high"] - prev["low"]), "S2": p - (prev["high"] - prev["low"]),
    }


def build_levels(df: pd.DataFrame, daily: pd.DataFrame | None = None, max_levels: int = 12):
    """Tüm kaynaklardan seviye üretir, puanlar. df: indikatörlü ana TF verisi."""
    price = float(df["close"].iloc[-1])
    a = float(df["atr"].iloc[-1]) if "atr" in df and not np.isnan(df["atr"].iloc[-1]) else price * 0.003
    tol = a * 0.5
    n = len(df)
    cand: dict[str, dict] = {}  # anahtar -> {price, strength, sources, touches}

    def add(p: float, strength: float, src: str, touches: int = 0):
        key = None
        for k, v in cand.items():
            if abs(v["price"] - p) <= tol:
                key = k
                break
        if key is None:
            cand[f"{p:.2f}"] = {"price": p, "strength": strength, "sources": [src], "touches": touches}
        else:
            v = cand[key]
            w = v["strength"] + strength
            v["price"] = (v["price"] * v["strength"] + p * strength) / w
            v["strength"] = w
            v["sources"].append(src)
            v["touches"] += touches

    highs, lows = swing_points(df, 5, 5)
    h2, l2 = swing_points(df, 12, 12)  # büyük swingler daha güçlü
    for tag, pts in (("Swing", highs + lows), ("Majör swing", h2 + l2)):
        mult = 1.0 if tag == "Swing" else 1.8
        for avg, touch, last in _cluster(pts, tol, n):
            recency = 0.5 + 0.5 * (last / max(n - 1, 1))
            add(avg, mult * (0.8 * touch + 0.6) * recency, f"{tag} x{touch}", touch)

    # Önceki gün / hafta / ay
    d = daily if daily is not None and len(daily) > 2 else df.resample("1D").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    if len(d) >= 2:
        pd_ = d.iloc[-2]
        add(float(pd_["high"]), 2.2, "Önceki gün yüksek")
        add(float(pd_["low"]), 2.2, "Önceki gün düşük")
        add(float(pd_["close"]), 1.2, "Önceki gün kapanış")
        pv = pivot_points(pd_)
        for k, v in pv.items():
            add(float(v), 1.3 if k != "P" else 1.8, f"Pivot {k}")
    if len(d) >= 8:
        w = d.iloc[-6:-1]
        add(float(w["high"].max()), 2.6, "Haftalık yüksek (5G)")
        add(float(w["low"].min()), 2.6, "Haftalık düşük (5G)")
    if len(d) >= 25:
        m = d.iloc[-21:-1]
        add(float(m["high"].max()), 2.8, "Aylık yüksek (20G)")
        add(float(m["low"].min()), 2.8, "Aylık düşük (20G)")

    # Fibonacci
    fib = fibonacci(df)
    for r, v in fib["retracements"].items():
        add(float(v), 2.0 if r in (0.5, 0.618) else 1.3, f"Fib {r}")

    # Hareketli ortalamalar (dinamik seviye)
    for col, s in (("ema50", 1.6), ("ema200", 2.6), ("kijun", 1.2)):
        if col in df and not np.isnan(df[col].iloc[-1]):
            add(float(df[col].iloc[-1]), s, col.upper() if col != "kijun" else "Kijun")

    # Yuvarlak seviyeler (altında psikolojik 50 / 10 dolar)
    base = round(price / 50) * 50
    for k in range(-3, 4):
        lv = base + 50 * k
        if abs(lv - price) < a * 12:
            add(float(lv), 1.6 if lv % 100 == 0 else 1.0, f"Psikolojik {lv:.0f}")

    levels: list[Level] = []
    for v in cand.values():
        kind = "support" if v["price"] < price else "resistance"
        # güç: 0-10'a normalle, yakınlık cezası yok
        strength = float(10.0 * (1 - np.exp(-v["strength"] / 9.0)))
        lv = Level(price=float(v["price"]), kind=kind, strength=strength,
                   sources=sorted(set(v["sources"])), touches=v["touches"])
        lv._lo, lv._hi = lv.price - tol / 2, lv.price + tol / 2
        levels.append(lv)

    # Fiyata yakın ve güçlü olanlar öne
    levels.sort(key=lambda L: -(L.strength / (1 + abs(L.price - price) / (a * 6))))
    keep = levels[:max_levels]
    keep.sort(key=lambda L: L.price)
    return keep, fib


def nearest(levels: list[Level], price: float, min_strength: float = 2.0):
    sup = [L for L in levels if L.price < price and L.strength >= min_strength]
    res = [L for L in levels if L.price > price and L.strength >= min_strength]
    s = sorted(sup, key=lambda L: price - L.price)
    r = sorted(res, key=lambda L: L.price - price)
    return s, r
