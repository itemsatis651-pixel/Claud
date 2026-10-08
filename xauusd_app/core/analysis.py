"""Tek zaman dilimi için tam teknik analiz: indikatör puanlama + seviyeler + formasyonlar."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import indicators as ind
from . import levels as lv
from . import patterns as pt


@dataclass
class Component:
    group: str
    name: str
    score: float      # -1 (güçlü düşüş) .. +1 (güçlü yükseliş)
    weight: float
    text: str


@dataclass
class Analysis:
    tf: str
    df: pd.DataFrame
    price: float
    atr: float
    score: float                      # -100..+100
    verdict: str
    regime: str
    components: list[Component] = field(default_factory=list)
    levels: list[lv.Level] = field(default_factory=list)
    fib: dict = field(default_factory=dict)
    structure: dict = field(default_factory=dict)
    candles: list[dict] = field(default_factory=list)
    divs: list[dict] = field(default_factory=list)
    shapes: list[dict] = field(default_factory=list)
    fvgs: list[dict] = field(default_factory=list)
    sweep: dict | None = None
    group_scores: dict = field(default_factory=dict)

    @property
    def bias(self) -> int:
        return 1 if self.score >= 20 else -1 if self.score <= -20 else 0


def _verdict(score: float) -> str:
    if score >= 60: return "GÜÇLÜ ALIŞ"
    if score >= 25: return "ALIŞ EĞİLİMİ"
    if score > -25: return "NÖTR / KARARSIZ"
    if score > -60: return "SATIŞ EĞİLİMİ"
    return "GÜÇLÜ SATIŞ"


def _pct_rank(s: pd.Series, window: int = 200) -> float:
    s = s.dropna().tail(window)
    if len(s) < 20:
        return 0.5
    return float((s < s.iloc[-1]).mean())


def analyze(raw: pd.DataFrame, tf: str, daily: pd.DataFrame | None = None) -> Analysis:
    d = ind.add_all(raw)
    last, prev = d.iloc[-1], d.iloc[-2]
    price, a = float(last["close"]), float(last["atr"])
    C: list[Component] = []

    def add(g, n, s, w, t):
        C.append(Component(g, n, float(np.clip(s, -1, 1)), w, t))

    # ------------------------------------------------------------ TREND
    e20, e50, e200 = last["ema20"], last["ema50"], last["ema200"]
    if not np.isnan(e200):
        pts = (price > e20) + (e20 > e50) + (e50 > e200)
        s = {3: 1.0, 2: 0.4, 1: -0.4, 0: -1.0}[int(pts)]
        txt = {3: "Fiyat > EMA20 > EMA50 > EMA200: tam yükseliş dizilimi.",
               0: "Fiyat < EMA20 < EMA50 < EMA200: tam düşüş dizilimi."}.get(
            int(pts), f"EMA dizilimi karışık (EMA20 {e20:.1f}, EMA50 {e50:.1f}, EMA200 {e200:.1f}): trend net değil / geçiş.")
        add("Trend", "EMA dizilimi", s, 3.0, txt)
        dist = (price - e200) / a
        add("Trend", "EMA200 konumu", np.tanh(dist / 6), 2.0,
            f"Fiyat EMA200'ün {'üstünde' if dist > 0 else 'altında'} ({abs(dist):.1f} ATR uzakta): uzun vadeli yön {'yukarı' if dist > 0 else 'aşağı'}.")
    else:
        add("Trend", "EMA dizilimi", 0.4 if price > e50 else -0.4, 2.0, "EMA200 için yeterli veri yok; EMA50'ye göre değerlendirildi.")

    slope = (last["ema50"] - d["ema50"].iloc[-6]) / a if not np.isnan(d["ema50"].iloc[-6]) else 0
    add("Trend", "EMA50 eğimi", np.tanh(slope / 1.2), 1.5,
        f"EMA50 son 5 mumda {abs(slope):.2f} ATR {'yükseldi' if slope > 0 else 'düştü'}.")

    add("Trend", "Supertrend", float(last["st_dir"]), 2.0,
        f"Supertrend {'yükseliş' if last['st_dir'] > 0 else 'düşüş'} modunda (seviye {last['st_line']:.1f}).")

    if not np.isnan(last["span_a"]) and not np.isnan(last["span_b"]):
        top, bot = max(last["span_a"], last["span_b"]), min(last["span_a"], last["span_b"])
        if price > top: s, t = 0.8, "Fiyat Ichimoku bulutunun üstünde."
        elif price < bot: s, t = -0.8, "Fiyat Ichimoku bulutunun altında."
        else: s, t = 0.0, "Fiyat bulutun içinde: kararsızlık bölgesi."
        if last["tenkan"] > last["kijun"]: s += 0.2; t += " Tenkan>Kijun (kısa vade pozitif)."
        else: s -= 0.2; t += " Tenkan<Kijun (kısa vade negatif)."
        add("Trend", "Ichimoku", s, 2.0, t)

    adx_v = float(last["adx"]) if not np.isnan(last["adx"]) else 15
    di_sign = 1 if last["pdi"] > last["mdi"] else -1
    add("Trend", "ADX / DI", di_sign * np.clip((adx_v - 10) / 30, 0, 1), 2.0,
        f"ADX {adx_v:.0f} ({'güçlü trend' if adx_v >= 25 else 'zayıf trend/yatay'}), "
        f"{'+DI > -DI: alıcılar baskın' if di_sign > 0 else '-DI > +DI: satıcılar baskın'}.")

    st = pt.market_structure(d)
    add("Yapı", "Piyasa yapısı", st["trend"] * 0.9, 3.0,
        f"{st['label']} ({st['seq']}). " + (" ".join(st["events"]) if st["events"] else "Yapı kırılımı yok."))
    if any("CHoCH" in e for e in st["events"]):
        add("Yapı", "CHoCH uyarısı", 0.8 if "↑" in " ".join(st["events"]) else -0.8, 2.0,
            "Karakter değişimi: önceki trendin sonu olabilir, ters yönlü yapı başladı.")

    # ------------------------------------------------------------ MOMENTUM
    r = float(last["rsi"]) if not np.isnan(last["rsi"]) else 50
    if r >= 70: s, t = 0.2, f"RSI {r:.0f}: aşırı alım bölgesi. Güçlü momentum ama düzeltme riski yüksek, yeni alışta dikkat."
    elif r >= 55: s, t = 0.7, f"RSI {r:.0f}: boğa bölgesi, momentum yukarı."
    elif r > 45: s, t = (r - 50) / 10, f"RSI {r:.0f}: nötr bölge."
    elif r > 30: s, t = -0.7, f"RSI {r:.0f}: ayı bölgesi, momentum aşağı."
    else: s, t = -0.2, f"RSI {r:.0f}: aşırı satım bölgesi. Düşüş güçlü ama tepki yükselişi olabilir, yeni satışta dikkat."
    add("Momentum", "RSI", s, 2.5, t)

    mh, mh_prev = last["macd_hist"], prev["macd_hist"]
    s = 0.5 * np.sign(last["macd"] - last["macd_sig"]) + 0.3 * np.sign(last["macd"]) + 0.2 * np.sign(mh - mh_prev)
    add("Momentum", "MACD", s, 2.5,
        f"MACD sinyalin {'üstünde' if last['macd'] > last['macd_sig'] else 'altında'}, sıfırın {'üstünde' if last['macd'] > 0 else 'altında'}, "
        f"histogram {'büyüyor' if mh > mh_prev else 'küçülüyor'}.")

    k, dd = last["stoch_k"], last["stoch_d"]
    if not np.isnan(k):
        cross_up = prev["stoch_k"] <= prev["stoch_d"] and k > dd
        cross_dn = prev["stoch_k"] >= prev["stoch_d"] and k < dd
        s = 0.4 * np.sign(k - dd)
        t = f"Stokastik K {k:.0f} / D {dd:.0f}."
        if k < 20 and cross_up: s, t = 0.9, t + " Aşırı satımda yukarı kesişim: alış sinyali."
        elif k > 80 and cross_dn: s, t = -0.9, t + " Aşırı alımda aşağı kesişim: satış sinyali."
        elif k > 80: s, t = 0.0, t + " Aşırı alım bölgesi."
        elif k < 20: s, t = 0.0, t + " Aşırı satım bölgesi."
        add("Momentum", "Stokastik", s, 1.5, t)

    cci_v = last["cci"]
    if not np.isnan(cci_v):
        add("Momentum", "CCI", np.tanh(cci_v / 150), 1.0, f"CCI {cci_v:.0f} ({'+100 üstü güçlü alım' if cci_v > 100 else '-100 altı güçlü satım' if cci_v < -100 else 'normal aralık'}).")

    # ------------------------------------------------------------ VOLATİLİTE
    bbw_rank = _pct_rank(d["bb_width"])
    pctb = last["bb_pctb"]
    if not np.isnan(pctb):
        t = f"%B {pctb:.2f}: fiyat bandın {'üst' if pctb > 0.8 else 'alt' if pctb < 0.2 else 'orta'} kısmında."
        s = 0.3 if 0.5 < pctb <= 0.95 else -0.3 if 0.05 <= pctb < 0.5 else 0.0
        if pctb > 1: t += " Üst bant dışı: sert momentum ya da aşırı uzama."
        if pctb < 0: t += " Alt bant dışı: sert momentum ya da aşırı uzama."
        add("Volatilite", "Bollinger", s, 1.0, t)

    # ------------------------------------------------------------ HACİM / VWAP
    obv_s = d["obv"]
    obv_slope = obv_s.iloc[-1] - obv_s.iloc[-11]
    price_slope = price - d["close"].iloc[-11]
    if np.sign(obv_slope) == np.sign(price_slope) and obv_slope != 0:
        add("Hacim", "OBV (tick hacim)", np.sign(obv_slope) * 0.6, 1.0, "Hacim akışı fiyat yönünü doğruluyor.")
    elif obv_slope != 0:
        add("Hacim", "OBV (tick hacim)", -np.sign(price_slope) * 0.3, 1.0, "Hacim akışı fiyatı doğrulamıyor (olası uyumsuzluk).")
    if not np.isnan(last["vwap"]):
        add("Hacim", "VWAP", 0.5 if price > last["vwap"] else -0.5, 1.0,
            f"Fiyat günlük VWAP'ın ({last['vwap']:.1f}) {'üstünde: alıcılar kontrolde' if price > last['vwap'] else 'altında: satıcılar kontrolde'}.")

    # ------------------------------------------------------------ FORMASYONLAR
    candles = pt.candle_patterns(d, 3)
    for c in candles:
        if c["yon"] != 0:
            decay = 1.0 if c["bar"] == 0 else 0.6 if c["bar"] == 1 else 0.35
            add("Formasyon", c["ad"], c["yon"] * 0.9 * decay, 1.5,
                f"{c['bar']} mum önce: {c['ad']}" if c["bar"] else f"Son mumda: {c['ad']}")
    divs = pt.divergences(d, "rsi") + pt.divergences(d, "macd_hist")
    for dv in divs:
        add("Formasyon", dv["ad"], dv["yon"] * 0.8, 2.0, dv["aciklama"])
    shapes = pt.double_top_bottom(d)
    for sh in shapes:
        add("Formasyon", sh["ad"], sh["yon"] * (0.9 if sh["kirildi"] else 0.4), 2.0,
            f"{sh['ad']} — boyun çizgisi {sh['seviye']:.1f}.")
    sweep = pt.liquidity_sweep(d)
    if sweep:
        add("Formasyon", "Likidite avı", sweep["yon"] * 0.9, 2.0,
            f"{sweep['ad']} ({sweep['seviye']:.1f}). Stop avı sonrası ters yön hareketi sık görülür.")
    fvgs = pt.fair_value_gaps(d)

    # ------------------------------------------------------------ SEVİYELER
    levels, fib = lv.build_levels(d, daily)
    sup, res = lv.nearest(levels, price, 2.0)
    if sup:
        dist = (price - sup[0].price) / a
        if dist < 0.7:
            add("Seviye", "Destek yakınlığı", 0.8, 2.5,
                f"Fiyat güçlü destek {sup[0].price:.1f}'e çok yakın ({dist:.1f} ATR): {', '.join(sup[0].sources[:3])}. Alıcı tepkisi beklenebilir.")
    if res:
        dist = (res[0].price - price) / a
        if dist < 0.7:
            add("Seviye", "Direnç yakınlığı", -0.8, 2.5,
                f"Fiyat güçlü direnç {res[0].price:.1f}'e çok yakın ({dist:.1f} ATR): {', '.join(res[0].sources[:3])}. Satıcı tepkisi beklenebilir.")

    # ------------------------------------------------------------ TOPLAM
    wsum = sum(c.weight for c in C)
    score = 100 * sum(c.score * c.weight for c in C) / wsum if wsum else 0.0
    groups = {}
    for g in sorted({c.group for c in C}):
        cs = [c for c in C if c.group == g]
        groups[g] = 100 * sum(c.score * c.weight for c in cs) / sum(c.weight for c in cs)

    if bbw_rank < 0.15:
        regime = "SIKIŞMA (düşük volatilite) — sert kırılım yaklaşıyor olabilir"
    elif adx_v >= 25:
        regime = "TREND — trend takibi stratejileri öne çıkar"
    elif adx_v < 18:
        regime = "YATAY / MENZİL — destek-direnç arası al-sat"
    else:
        regime = "GEÇİŞ — trend oluşuyor veya zayıflıyor"

    return Analysis(tf=tf, df=d, price=price, atr=a, score=float(score), verdict=_verdict(score), regime=regime,
                    components=C, levels=levels, fib=fib, structure=st, candles=candles, divs=divs,
                    shapes=shapes, fvgs=fvgs, sweep=sweep, group_scores=groups)
