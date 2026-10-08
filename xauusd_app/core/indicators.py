"""Teknik indikatörler (saf pandas/numpy, şeffaf ve test edilebilir)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.where(dn != 0, 100.0)


def macd(close: pd.Series, fast=12, slow=26, signal=9):
    line = ema(close, fast) - ema(close, slow)
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return line, sig, line - sig


def true_range(df: pd.DataFrame) -> pd.Series:
    pc = df["close"].shift()
    return pd.concat(
        [df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1
    ).max(axis=1)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    return true_range(df).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def stochastic(df: pd.DataFrame, k=14, d=3, smooth=3):
    ll = df["low"].rolling(k).min()
    hh = df["high"].rolling(k).max()
    raw = 100 * (df["close"] - ll) / (hh - ll).replace(0, np.nan)
    kk = raw.rolling(smooth).mean()
    return kk, kk.rolling(d).mean()


def adx(df: pd.DataFrame, n: int = 14):
    up = df["high"].diff()
    dn = -df["low"].diff()
    plus = np.where((up > dn) & (up > 0), up, 0.0)
    minus = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = atr(df, n)
    pdi = 100 * pd.Series(plus, index=df.index).ewm(alpha=1 / n, adjust=False, min_periods=n).mean() / a
    mdi = 100 * pd.Series(minus, index=df.index).ewm(alpha=1 / n, adjust=False, min_periods=n).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False, min_periods=n).mean(), pdi, mdi


def bollinger(close: pd.Series, n=20, k=2.0):
    mid = sma(close, n)
    sd = close.rolling(n, min_periods=n).std(ddof=0)
    up, lo = mid + k * sd, mid - k * sd
    width = (up - lo) / mid
    pct_b = (close - lo) / (up - lo).replace(0, np.nan)
    return up, mid, lo, width, pct_b


def cci(df: pd.DataFrame, n: int = 20) -> pd.Series:
    tp = (df["high"] + df["low"] + df["close"]) / 3
    ma = tp.rolling(n).mean()
    md = tp.rolling(n).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    return (tp - ma) / (0.015 * md.replace(0, np.nan))


def williams_r(df: pd.DataFrame, n: int = 14) -> pd.Series:
    hh = df["high"].rolling(n).max()
    ll = df["low"].rolling(n).min()
    return -100 * (hh - df["close"]) / (hh - ll).replace(0, np.nan)


def supertrend(df: pd.DataFrame, n: int = 10, mult: float = 3.0):
    """Döner: (çizgi, yön) — yön +1 yükseliş, -1 düşüş."""
    a = atr(df, n).to_numpy()
    hl2 = ((df["high"] + df["low"]) / 2).to_numpy()
    close = df["close"].to_numpy()
    ub = hl2 + mult * a
    lb = hl2 - mult * a
    m = len(df)
    fub, flb = ub.copy(), lb.copy()
    direction = np.ones(m)
    line = np.full(m, np.nan)
    for i in range(1, m):
        if np.isnan(a[i]):
            continue
        fub[i] = ub[i] if (ub[i] < fub[i - 1] or close[i - 1] > fub[i - 1] or np.isnan(fub[i - 1])) else fub[i - 1]
        flb[i] = lb[i] if (lb[i] > flb[i - 1] or close[i - 1] < flb[i - 1] or np.isnan(flb[i - 1])) else flb[i - 1]
        if direction[i - 1] == -1 and close[i] > fub[i - 1]:
            direction[i] = 1
        elif direction[i - 1] == 1 and close[i] < flb[i - 1]:
            direction[i] = -1
        else:
            direction[i] = direction[i - 1]
        line[i] = flb[i] if direction[i] == 1 else fub[i]
    return pd.Series(line, index=df.index), pd.Series(direction, index=df.index)


def ichimoku(df: pd.DataFrame, t=9, k=26, b=52):
    tenkan = (df["high"].rolling(t).max() + df["low"].rolling(t).min()) / 2
    kijun = (df["high"].rolling(k).max() + df["low"].rolling(k).min()) / 2
    span_a = ((tenkan + kijun) / 2).shift(k)
    span_b = ((df["high"].rolling(b).max() + df["low"].rolling(b).min()) / 2).shift(k)
    return tenkan, kijun, span_a, span_b


def obv(df: pd.DataFrame) -> pd.Series:
    vol = df["volume"] if "volume" in df else pd.Series(1.0, index=df.index)
    return (np.sign(df["close"].diff().fillna(0)) * vol).cumsum()


def vwap_session(df: pd.DataFrame) -> pd.Series:
    """Günlük sıfırlanan VWAP (tick hacmiyle)."""
    tp = (df["high"] + df["low"] + df["close"]) / 3
    vol = df["volume"].replace(0, np.nan).fillna(1.0) if "volume" in df else pd.Series(1.0, index=df.index)
    day = df.index.normalize()
    return (tp * vol).groupby(day).cumsum() / vol.groupby(day).cumsum()


def donchian(df: pd.DataFrame, n: int = 20):
    return df["high"].rolling(n).max(), df["low"].rolling(n).min()


def add_all(df: pd.DataFrame) -> pd.DataFrame:
    """Tüm indikatörleri DataFrame'e ekler (kopya döner)."""
    d = df.copy()
    c = d["close"]
    for n in (9, 20, 50, 100, 200):
        d[f"ema{n}"] = ema(c, n)
    d["sma50"], d["sma200"] = sma(c, 50), sma(c, 200)
    d["rsi"] = rsi(c, 14)
    d["macd"], d["macd_sig"], d["macd_hist"] = macd(c)
    d["atr"] = atr(d, 14)
    d["stoch_k"], d["stoch_d"] = stochastic(d)
    d["adx"], d["pdi"], d["mdi"] = adx(d)
    d["bb_up"], d["bb_mid"], d["bb_lo"], d["bb_width"], d["bb_pctb"] = bollinger(c)
    d["cci"] = cci(d)
    d["willr"] = williams_r(d)
    d["st_line"], d["st_dir"] = supertrend(d)
    d["tenkan"], d["kijun"], d["span_a"], d["span_b"] = ichimoku(d)
    d["obv"] = obv(d)
    d["vwap"] = vwap_session(d)
    d["don_hi"], d["don_lo"] = donchian(d, 20)
    return d
