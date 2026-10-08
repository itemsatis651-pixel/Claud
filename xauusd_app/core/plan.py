"""İşlem planı üretici: 4H (ana yön) + seçilen zaman dilimi (giriş) birleşimi.

Her plan: giriş, stop, TP'ler, R:R, güven skoru ve Türkçe gerekçeler.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .analysis import Analysis
from . import levels as lv

CONTRACT_OZ = 100  # 1 standart lot XAUUSD = 100 ons -> 1$ hareket = 100$ (lot başına)


@dataclass
class Plan:
    direction: str                 # "AL" | "SAT"
    entry_type: str
    entry: float
    stop: float
    targets: list[float]
    confidence: float              # 0-100
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    invalidation: str = ""
    management: list[str] = field(default_factory=list)

    @property
    def risk(self) -> float:
        return abs(self.entry - self.stop)

    def rr(self, i: int = 0) -> float:
        return abs(self.targets[i] - self.entry) / self.risk if self.risk else 0.0


def lot_size(balance: float, risk_pct: float, stop_dist: float) -> dict:
    risk_usd = balance * risk_pct / 100
    if stop_dist <= 0:
        return {"risk_usd": risk_usd, "lot": 0.0}
    lot = risk_usd / (stop_dist * CONTRACT_OZ)
    return {"risk_usd": risk_usd, "lot": float(max(0.0, np.floor(lot * 100) / 100))}


def _build(direction: int, htf: Analysis, ltf: Analysis) -> Plan | None:
    """direction: +1 alış, -1 satış. Seçilen zaman diliminin ATR/seviyeleriyle plan kurar."""
    p, a = ltf.price, ltf.atr
    name = "AL" if direction > 0 else "SAT"
    sup, res = lv.nearest(ltf.levels, p, 2.0)
    # H4 seviyeleri de hedef/stop kaynağı (daha güçlü)
    hsup, hres = lv.nearest(htf.levels, p, 3.0)
    support = sorted(sup + hsup, key=lambda L: p - L.price)
    resist = sorted(res + hres, key=lambda L: L.price - p)
    entry_lv = (support if direction > 0 else resist)
    opposite = (resist if direction > 0 else support)

    reasons, warns = [], []
    score = 50.0

    # --- Giriş
    entry_type, entry = "Piyasa fiyatı (şimdi)", p
    near = entry_lv[0] if entry_lv else None
    if near is not None and abs(p - near.price) <= 0.5 * a:
        entry_type = f"Bölgeden tepki girişi ({near.price:.1f} {'desteği' if direction > 0 else 'direnci'} yakın)"
        reasons.append(f"Fiyat {near.price:.1f} seviyesine {abs(p - near.price) / a:.1f} ATR mesafede ({', '.join(near.sources[:3])}); "
                       f"bu seviyeden {'alıcı' if direction > 0 else 'satıcı'} tepkisi bekleniyor.")
        score += 8
    elif near is not None and abs(p - near.price) <= 3 * a:
        entry = near.price + (0.15 * a if direction > 0 else -0.15 * a)
        entry_type = f"Geri çekilme limit emri ({near.price:.1f} {'desteğine' if direction > 0 else 'direncine'} yakın)"
        reasons.append(f"Fiyat şu an seviyeden uzak ({abs(p - near.price) / a:.1f} ATR); kovalamak yerine {entry:.1f} civarında "
                       f"limit emirle {'alış' if direction > 0 else 'satış'} daha iyi risk/ödül verir.")
    else:
        warns.append("Yakın güçlü seviye yok: giriş seviyeden uzak, kovalama riski var.")
        score -= 6

    # --- Stop: seviyenin ötesi + ATR tamponu, yapı noktası dikkate alınır
    st = ltf.structure
    if near is not None:
        base = near.price
    else:
        base = p
    if direction > 0:
        stop = min(entry - 1.0 * a, base - 0.6 * a)
        sw = st.get("last_low")
        if sw is not None and sw < entry and entry - sw <= 3 * a:
            stop = min(stop, sw - 0.3 * a)
    else:
        stop = max(entry + 1.0 * a, base + 0.6 * a)
        sw = st.get("last_high")
        if sw is not None and sw > entry and sw - entry <= 3 * a:
            stop = max(stop, sw + 0.3 * a)
    # spread/gürültü tamponu: stop en az 0.8$ olsun
    if abs(entry - stop) < 0.8:
        stop = entry - 0.8 * direction
    risk = abs(entry - stop)

    # --- Hedefler: karşı yöndeki sonraki seviyeler, en az 1R uzakta
    tps = []
    for L in opposite:
        dist = (L.price - entry) * direction
        if risk * 1.3 <= dist <= risk * 6 and (not tps or abs(L.price - tps[-1]) > 0.5 * a):
            tps.append(L.price - (0.1 * a * direction))  # seviyenin hemen önünde çık
        if len(tps) == 3:
            break
    fallback = [1.5, 2.5, 4.0]
    for m in fallback:
        if len(tps) >= 3:
            break
        cand = entry + direction * risk * m
        if not tps or (cand - tps[-1]) * direction > 0.5 * a:
            tps.append(cand)
    tps = sorted(tps, key=lambda x: (x - entry) * direction)[:3]

    # --- Güven skoru (her etken açıklamalı)
    h_s, l_s = htf.score * direction, ltf.score * direction
    if h_s >= 25:
        score += min(20, h_s * 0.3); reasons.append(f"4H ana yön {htf.verdict} (skor {htf.score:+.0f}): işlem trend yönünde.")
    elif h_s <= -25:
        score -= min(25, -h_s * 0.35); warns.append(f"4H ana yön {htf.verdict} (skor {htf.score:+.0f}): bu plan TREND'E KARŞI, daha riskli.")
    else:
        reasons.append(f"4H yön nötr (skor {htf.score:+.0f}): net bir trend desteği yok.")
    if l_s >= 25:
        score += min(18, l_s * 0.25); reasons.append(f"{ltf.tf} analizi {ltf.verdict} (skor {ltf.score:+.0f}): giriş zamanlaması destekliyor.")
    elif l_s <= -25:
        score -= min(20, -l_s * 0.3); warns.append(f"{ltf.tf} analizi ters yönde ({ltf.verdict}, skor {ltf.score:+.0f}): giriş zamanlaması uygun değil, onay bekle.")
    if h_s >= 25 and l_s >= 25:
        score += 6; reasons.append("Çoklu zaman dilimi uyumu: 4H ve giriş zaman dilimi aynı yönde.")

    # Piyasa yapısı
    if st.get("trend") == direction:
        score += 5; reasons.append(f"{ltf.tf} piyasa yapısı lehine ({st['label']}).")
    elif st.get("trend") == -direction:
        score -= 5; warns.append(f"{ltf.tf} piyasa yapısı aleyhine ({st['label']}).")

    # RSI aşırılığı
    r = float(ltf.df["rsi"].iloc[-1])
    if direction > 0 and r > 70:
        score -= 8; warns.append(f"RSI {r:.0f} aşırı alımda: alışta zirve riski.")
    if direction < 0 and r < 30:
        score -= 8; warns.append(f"RSI {r:.0f} aşırı satımda: satışta dip riski.")

    # Mum / uyumsuzluk / likidite desteği
    for c in ltf.candles:
        if c["yon"] == direction and c["bar"] <= 1:
            score += 4; reasons.append(f"Mum onayı: {c['ad']}.")
            break
    for dv in ltf.divs:
        if dv["yon"] == direction:
            score += 4; reasons.append(f"{dv['ad']}: {dv['aciklama']}")
            break
    if ltf.sweep and ltf.sweep["yon"] == direction:
        score += 5; reasons.append(ltf.sweep["ad"] + ": stoplar toplandı, ters hareket potansiyeli.")
    if opposite:
        d0 = abs(opposite[0].price - entry) / a
        if d0 < 1.0:
            score -= 8; warns.append(f"Karşı yönde çok yakın güçlü seviye var ({opposite[0].price:.1f}, {d0:.1f} ATR): hedef alanı dar.")

    # Rejim
    if "SIKIŞMA" in ltf.regime:
        warns.append("Volatilite sıkışmış: yön belli olana dek sahte kırılım riski yüksek.")
        score -= 3

    plan = Plan(direction=name, entry_type=entry_type, entry=float(entry), stop=float(stop),
                targets=[float(t) for t in tps], confidence=float(np.clip(score, 5, 95)),
                reasons=reasons, warnings=warns)
    if plan.risk <= 0 or len(plan.targets) < 1:
        return None
    rr1 = plan.rr(0)
    if rr1 < 1.2:
        plan.warnings.append(f"TP1'e risk/ödül {rr1:.2f}: zayıf (hedef ≥1.5R olmalı).")
        plan.confidence = max(5.0, plan.confidence - 8)
    if direction > 0:
        plan.invalidation = f"{ltf.tf} mumu {plan.stop:.1f} altında kapanırsa plan geçersiz; alış tezi bozulur."
    else:
        plan.invalidation = f"{ltf.tf} mumu {plan.stop:.1f} üstünde kapanırsa plan geçersiz; satış tezi bozulur."
    plan.management = [
        f"TP1 ({plan.targets[0]:.1f}) görülünce pozisyonun ~%50'sini kapat, stopu girişe ({plan.entry:.1f}) çek.",
        (f"TP2 ({plan.targets[1]:.1f}) civarında %25 daha kapat; kalanı {ltf.tf} Supertrend ({ltf.df['st_line'].iloc[-1]:.1f}) ile takip et."
         if len(plan.targets) > 1 else "Kalanı Supertrend ile takip et."),
        "Haber saatlerinde (NFP, CPI, FOMC) spread açılır, işlemden önce takvime bak.",
    ]
    return plan


def build_plans(htf: Analysis, ltf: Analysis) -> dict:
    """Döner: {'main': Plan|None, 'alt': Plan|None, 'long': Plan|None, 'short': Plan|None, 'decision': str, 'summary': [str]}"""
    longp, shortp = _build(+1, htf, ltf), _build(-1, htf, ltf)
    plans = [x for x in (longp, shortp) if x]
    plans.sort(key=lambda x: -x.confidence)
    main = plans[0] if plans else None
    alt = plans[1] if len(plans) > 1 else None
    threshold = 62
    decision = "BEKLE"
    summary = []
    if main and main.confidence >= threshold and main.rr(0) >= 1.2:
        decision = main.direction
        summary.append(f"Ana plan: {main.direction} (güven %{main.confidence:.0f}). 4H {htf.verdict}, {ltf.tf} {ltf.verdict}.")
    else:
        summary.append("Şu an yüksek kaliteli bir kurulum yok: BEKLE. Aşağıdaki senaryolar tetiklenirse plan devreye girer.")
        if main:
            summary.append(f"En iyi aday {main.direction} planı (güven %{main.confidence:.0f}) eşiğin ({threshold}) altında.")
    return {"main": main, "alt": alt, "long": longp, "short": shortp, "decision": decision, "summary": summary,
            "threshold": threshold}
