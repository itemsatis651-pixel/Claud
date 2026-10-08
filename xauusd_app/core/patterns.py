"""Formasyonlar: mum formasyonları, piyasa yapısı (BOS/CHoCH), uyumsuzluk, çift tepe/dip, FVG, likidite avı."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .levels import swing_points


def candle_patterns(df: pd.DataFrame, lookback: int = 3) -> list[dict]:
    """Son birkaç mumdaki formasyonlar. Döner: [{ad, yön(+1/-1/0), bar}]"""
    out = []
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    atr_ = df["atr"].to_numpy() if "atr" in df else np.full(len(df), np.nan)
    n = len(df)
    for i in range(max(2, n - lookback), n):
        body = abs(c[i] - o[i])
        rng = h[i] - l[i]
        if rng <= 0:
            continue
        upper = h[i] - max(o[i], c[i])
        lower = min(o[i], c[i]) - l[i]
        a = atr_[i] if not np.isnan(atr_[i]) else rng
        ago = n - 1 - i
        # Doji
        if body <= rng * 0.1 and rng > a * 0.5:
            out.append({"ad": "Doji (kararsızlık)", "yon": 0, "bar": ago})
        # Çekiç / Kayan yıldız (pin bar)
        if lower >= body * 2 and upper <= body * 0.6 and rng > a * 0.7:
            out.append({"ad": "Çekiç / Boğa pin bar", "yon": 1, "bar": ago})
        if upper >= body * 2 and lower <= body * 0.6 and rng > a * 0.7:
            out.append({"ad": "Kayan yıldız / Ayı pin bar", "yon": -1, "bar": ago})
        # Yutan mum
        pb = abs(c[i - 1] - o[i - 1])
        if c[i] > o[i] and c[i - 1] < o[i - 1] and c[i] >= o[i - 1] and o[i] <= c[i - 1] and body > pb:
            out.append({"ad": "Boğa yutan mum", "yon": 1, "bar": ago})
        if c[i] < o[i] and c[i - 1] > o[i - 1] and c[i] <= o[i - 1] and o[i] >= c[i - 1] and body > pb:
            out.append({"ad": "Ayı yutan mum", "yon": -1, "bar": ago})
        # İç mum
        if h[i] < h[i - 1] and l[i] > l[i - 1]:
            out.append({"ad": "İç mum (sıkışma)", "yon": 0, "bar": ago})
        # Sabah/Akşam yıldızı (3 mum)
        if i >= 2:
            b1 = abs(c[i - 2] - o[i - 2])
            b2 = abs(c[i - 1] - o[i - 1])
            mid1 = (o[i - 2] + c[i - 2]) / 2
            if c[i - 2] < o[i - 2] and b2 < b1 * 0.5 and c[i] > o[i] and c[i] > mid1:
                out.append({"ad": "Sabah yıldızı", "yon": 1, "bar": ago})
            if c[i - 2] > o[i - 2] and b2 < b1 * 0.5 and c[i] < o[i] and c[i] < mid1:
                out.append({"ad": "Akşam yıldızı", "yon": -1, "bar": ago})
        # Güçlü marubozu
        if body >= rng * 0.85 and rng > a * 1.2:
            out.append({"ad": "Güçlü " + ("boğa" if c[i] > o[i] else "ayı") + " mum (marubozu)",
                        "yon": 1 if c[i] > o[i] else -1, "bar": ago})
    return out


def market_structure(df: pd.DataFrame, left: int = 4, right: int = 4) -> dict:
    """HH/HL/LH/LL, trend yapısı, BOS ve CHoCH."""
    highs, lows = swing_points(df, left, right)
    res = {"trend": 0, "label": "Belirsiz", "events": [], "last_high": None, "last_low": None, "seq": ""}
    if len(highs) < 2 or len(lows) < 2:
        return res
    hh = highs[-1][1] > highs[-2][1]
    hl = lows[-1][1] > lows[-2][1]
    lh = highs[-1][1] < highs[-2][1]
    ll = lows[-1][1] < lows[-2][1]
    res["last_high"], res["last_low"] = highs[-1][1], lows[-1][1]
    res["prev_high"], res["prev_low"] = highs[-2][1], lows[-2][1]
    res["seq"] = f"{'HH' if hh else 'LH'} / {'HL' if hl else 'LL'}"
    if hh and hl:
        res["trend"], res["label"] = 1, "Yükseliş yapısı (HH+HL)"
    elif lh and ll:
        res["trend"], res["label"] = -1, "Düşüş yapısı (LH+LL)"
    else:
        res["label"] = "Karışık / geçiş yapısı"

    price = float(df["close"].iloc[-1])
    # BOS: yapı yönünde kırılım; CHoCH: yapıya karşı kırılım
    if res["trend"] == 1:
        if price > highs[-1][1]:
            res["events"].append("BOS ↑ (son tepe kırıldı, trend devamı)")
        if price < lows[-1][1]:
            res["events"].append("CHoCH ↓ (son dip kırıldı, trend değişimi uyarısı)")
    elif res["trend"] == -1:
        if price < lows[-1][1]:
            res["events"].append("BOS ↓ (son dip kırıldı, trend devamı)")
        if price > highs[-1][1]:
            res["events"].append("CHoCH ↑ (son tepe kırıldı, trend değişimi uyarısı)")
    else:
        if price > highs[-1][1]:
            res["events"].append("Son tepe yukarı kırıldı")
        if price < lows[-1][1]:
            res["events"].append("Son dip aşağı kırıldı")
    return res


def divergences(df: pd.DataFrame, osc: str = "rsi", left: int = 4, right: int = 4) -> list[dict]:
    """Fiyat–osilatör uyumsuzluğu (son iki swing)."""
    out = []
    if osc not in df:
        return out
    label = {"rsi": "RSI", "macd_hist": "MACD"}.get(osc, osc.upper())
    highs, lows = swing_points(df, left, right)
    n = len(df)
    s = df[osc].to_numpy()
    if len(highs) >= 2 and highs[-1][0] > n - 40:
        (i1, p1), (i2, p2) = highs[-2], highs[-1]
        if p2 > p1 and s[i2] < s[i1] and not np.isnan(s[i1]) and not np.isnan(s[i2]):
            out.append({"ad": f"Düşüş uyumsuzluğu ({label})", "yon": -1,
                        "aciklama": "Fiyat yeni tepe yaparken osilatör yapmadı: yükseliş ivmesi zayıflıyor."})
        if p2 < p1 and s[i2] > s[i1] and not np.isnan(s[i1]) and not np.isnan(s[i2]):
            out.append({"ad": f"Gizli düşüş uyumsuzluğu ({label})", "yon": -1,
                        "aciklama": "Düşen tepede osilatör güçlü: düşüş trendinin devamı olası."})
    if len(lows) >= 2 and lows[-1][0] > n - 40:
        (i1, p1), (i2, p2) = lows[-2], lows[-1]
        if p2 < p1 and s[i2] > s[i1] and not np.isnan(s[i1]) and not np.isnan(s[i2]):
            out.append({"ad": f"Yükseliş uyumsuzluğu ({label})", "yon": 1,
                        "aciklama": "Fiyat yeni dip yaparken osilatör yapmadı: düşüş ivmesi zayıflıyor."})
        if p2 > p1 and s[i2] < s[i1] and not np.isnan(s[i1]) and not np.isnan(s[i2]):
            out.append({"ad": f"Gizli yükseliş uyumsuzluğu ({label})", "yon": 1,
                        "aciklama": "Yükselen dipte osilatör düşük: yükseliş trendinin devamı olası."})
    return out


def double_top_bottom(df: pd.DataFrame) -> list[dict]:
    out = []
    highs, lows = swing_points(df, 5, 5)
    a = float(df["atr"].iloc[-1]) if "atr" in df else float(df["close"].iloc[-1]) * 0.003
    price = float(df["close"].iloc[-1])
    n = len(df)
    if len(highs) >= 2 and highs[-1][0] > n - 80:
        (i1, p1), (i2, p2) = highs[-2], highs[-1]
        if abs(p1 - p2) <= a * 0.5 and i2 - i1 >= 8:
            neck = float(df["low"].iloc[i1:i2 + 1].min())
            st = "boyun çizgisi kırıldı" if price < neck else "boyun çizgisi bekleniyor"
            out.append({"ad": f"Çift tepe ({st})", "yon": -1, "seviye": neck, "kirildi": price < neck})
    if len(lows) >= 2 and lows[-1][0] > n - 80:
        (i1, p1), (i2, p2) = lows[-2], lows[-1]
        if abs(p1 - p2) <= a * 0.5 and i2 - i1 >= 8:
            neck = float(df["high"].iloc[i1:i2 + 1].max())
            st = "boyun çizgisi kırıldı" if price > neck else "boyun çizgisi bekleniyor"
            out.append({"ad": f"Çift dip ({st})", "yon": 1, "seviye": neck, "kirildi": price > neck})
    return out


def fair_value_gaps(df: pd.DataFrame, lookback: int = 60, max_n: int = 3) -> list[dict]:
    """Doldurulmamış FVG (3 mumluk boşluk) — SMC dengesizlik bölgeleri."""
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    n = len(df)
    out = []
    for i in range(max(2, n - lookback), n):
        if l[i] > h[i - 2]:  # boğa FVG
            lo, hi = h[i - 2], l[i]
            if not (l[i + 1:] <= lo).any() if i + 1 < n else True:
                out.append({"tip": "Boğa FVG", "yon": 1, "alt": float(lo), "ust": float(hi), "bar": n - 1 - i})
        if h[i] < l[i - 2]:  # ayı FVG
            lo, hi = h[i], l[i - 2]
            if not (h[i + 1:] >= hi).any() if i + 1 < n else True:
                out.append({"tip": "Ayı FVG", "yon": -1, "alt": float(lo), "ust": float(hi), "bar": n - 1 - i})
    return out[-max_n:]


def liquidity_sweep(df: pd.DataFrame, window: int = 20) -> dict | None:
    """Son mum yakın tepe/dibin ötesine iğne atıp geri döndü mü (stop avı)?"""
    if len(df) < window + 2:
        return None
    prev = df.iloc[-window - 1:-1]
    last = df.iloc[-1]
    if last["high"] > prev["high"].max() and last["close"] < prev["high"].max():
        return {"ad": "Üst likidite avı (tepe süpürüldü, geri döndü)", "yon": -1, "seviye": float(prev["high"].max())}
    if last["low"] < prev["low"].min() and last["close"] > prev["low"].min():
        return {"ad": "Alt likidite avı (dip süpürüldü, geri döndü)", "yon": 1, "seviye": float(prev["low"].min())}
    return None
