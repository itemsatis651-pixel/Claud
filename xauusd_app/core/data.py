"""Veri katmanı: MT5 (Exness) -> yfinance yedek -> demo (sentetik) veri.

Hepsi aynı formatta DataFrame döner: index=datetime, kolonlar open/high/low/close/volume.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Zaman dilimi -> (dakika, yfinance interval)
TIMEFRAMES = {
    "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440,
}
RESAMPLE_RULE = {"M5": "5min", "M15": "15min", "M30": "30min", "H1": "1h", "H4": "4h", "D1": "1D"}


class DataError(RuntimeError):
    pass


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df[["open", "high", "low", "close", "volume"]].astype(float)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df.dropna(subset=["open", "high", "low", "close"])


def resample_ohlc(df: pd.DataFrame, tf: str) -> pd.DataFrame:
    out = df.resample(RESAMPLE_RULE[tf]).agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    )
    return out.dropna(subset=["open"])


# ---------------------------------------------------------------- MT5
def find_gold_symbol(mt5, preferred: str | None = None) -> str:
    if preferred:
        if mt5.symbol_select(preferred, True):
            return preferred
    names = [s.name for s in (mt5.symbols_get() or [])]
    cands = [n for n in names if n.upper().startswith("XAUUSD")]
    if not cands:
        raise DataError("MT5'te XAUUSD sembolü bulunamadı (Market Watch'a ekleyin).")
    cands.sort(key=len)  # 'XAUUSD' < 'XAUUSDm' < 'XAUUSDzero'
    mt5.symbol_select(cands[0], True)
    return cands[0]


def fetch_mt5(tf: str, bars: int = 3000, symbol: str | None = None):
    try:
        import MetaTrader5 as mt5
    except ImportError as e:
        raise DataError("MetaTrader5 paketi kurulu değil (pip install MetaTrader5).") from e
    if not mt5.initialize():
        raise DataError(f"MT5 başlatılamadı: {mt5.last_error()}. MT5 terminali açık ve girişli olmalı.")
    try:
        sym = find_gold_symbol(mt5, symbol)
        tfmap = {
            "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15, "M30": mt5.TIMEFRAME_M30,
            "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4, "D1": mt5.TIMEFRAME_D1,
        }
        rates = mt5.copy_rates_from_pos(sym, tfmap[tf], 0, bars)
        if rates is None or len(rates) == 0:
            raise DataError(f"{sym} için veri gelmedi: {mt5.last_error()}")
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        df = df.set_index("time").rename(columns={"tick_volume": "volume"})
        return _clean(df), sym
    finally:
        mt5.shutdown()


# ---------------------------------------------------------------- yfinance
def fetch_yf(tf: str, bars: int = 3000):
    try:
        import yfinance as yf
    except ImportError as e:
        raise DataError("yfinance kurulu değil (pip install yfinance).") from e
    base, period = {
        "M5": ("5m", "60d"), "M15": ("15m", "60d"), "M30": ("30m", "60d"),
        "H1": ("1h", "730d"), "H4": ("1h", "730d"), "D1": ("1d", "10y"),
    }[tf]
    raw = yf.download("GC=F", interval=base, period=period, progress=False, auto_adjust=False)
    if raw is None or raw.empty:
        raise DataError("yfinance'tan veri gelmedi.")
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    raw = raw.rename(columns=str.lower)
    raw.index = pd.to_datetime(raw.index).tz_localize(None)
    df = _clean(raw)
    if tf == "H4":
        df = resample_ohlc(df, "H4")
    return df.tail(bars), "GC=F (yfinance)"


# ---------------------------------------------------------------- demo
def synthetic(tf: str, bars: int = 3000, seed: int = 7):
    """Gerçekçi görünen sentetik altın verisi (sadece test/demo için!).

    Tüm zaman dilimleri aynı M5 serisinden türetilir, bu yüzden birbiriyle tutarlıdır."""
    rng = np.random.default_rng(seed)
    n = 160_000
    step_vol = 0.00035
    regime = np.repeat(rng.choice([-1, 0, 1], size=n // 2500 + 1, p=[0.3, 0.3, 0.4]), 2500)[:n]
    ret = regime * step_vol * 0.08 + rng.standard_normal(n) * step_vol
    close = 2400 * np.exp(np.cumsum(ret))
    open_ = np.r_[close[0], close[:-1]]
    spread = np.abs(rng.standard_normal(n)) * step_vol * close * 0.6
    idx = pd.date_range(end=pd.Timestamp.now().floor("5min"), periods=n, freq="5min")
    base = _clean(pd.DataFrame({
        "open": open_, "high": np.maximum(open_, close) + spread, "low": np.minimum(open_, close) - spread,
        "close": close, "volume": rng.integers(50, 800, n).astype(float)}, index=idx))
    df = base if tf == "M5" else resample_ohlc(base, tf)
    return df.tail(bars), "DEMO (sentetik)"


def load(tf: str, source: str = "auto", bars: int = 3000, symbol: str | None = None):
    """source: auto | mt5 | yfinance | demo. Döner: (df, sembol_etiketi, uyarı|None)."""
    errors = []
    order = {"auto": ["mt5", "yfinance"], "mt5": ["mt5"], "yfinance": ["yfinance"], "demo": ["demo"]}[source]
    for src in order:
        try:
            if src == "mt5":
                df, sym = fetch_mt5(tf, bars, symbol)
            elif src == "yfinance":
                df, sym = fetch_yf(tf, bars)
            else:
                df, sym = synthetic(tf, bars)
            warn = "; ".join(errors) if errors else None
            return df, sym, warn
        except DataError as e:
            errors.append(f"{src}: {e}")
    if source == "auto":
        df, sym = synthetic(tf, bars)
        return df, sym, "GERÇEK VERİ ALINAMADI, demo veri gösteriliyor. " + "; ".join(errors)
    raise DataError("; ".join(errors))
