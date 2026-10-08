"""XAUUSD Analiz Paneli — çalıştırma: streamlit run app.py"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import data
from core.analysis import analyze
from core.charts import build_chart
from core.plan import build_plans, lot_size

st.set_page_config(page_title="XAUUSD Analiz", page_icon="🥇", layout="wide")

# ------------------------------------------------------------------ yan menü
with st.sidebar:
    st.header("⚙️ Ayarlar")
    tf = st.selectbox("Giriş zaman dilimi", ["M5", "M15", "M30", "H1"], index=1,
                      help="4H her zaman ana yön için analiz edilir. Burada işlem açacağın zaman dilimini seç.")
    source = st.selectbox("Veri kaynağı", ["auto", "mt5", "yfinance", "demo"], index=0,
                          help="auto: önce MT5 (Exness), olmazsa yfinance, olmazsa demo.")
    symbol = st.text_input("MT5 sembol adı (boş = otomatik)", value="",
                           help="Exness'te altın XAUUSD veya XAUUSDm olabilir.")
    bars = st.slider("Mum sayısı", 500, 5000, 2000, 250)
    st.divider()
    st.subheader("💰 Risk yönetimi")
    balance = st.number_input("Hesap bakiyesi ($)", 10.0, 10_000_000.0, 1000.0, 100.0)
    risk_pct = st.slider("İşlem başı risk (%)", 0.25, 5.0, 1.0, 0.25)
    refresh = st.button("🔄 Verileri yenile", width="stretch")
    st.caption("Bu araç karar destek amaçlıdır; yatırım tavsiyesi değildir. Kâr garantisi yoktur.")


@st.cache_data(ttl=60, show_spinner=False)
def get(tf_, source_, bars_, symbol_):
    return data.load(tf_, source_, bars_, symbol_ or None)


if refresh:
    st.cache_data.clear()

try:
    with st.spinner("Veriler çekiliyor ve analiz ediliyor..."):
        df4, sym, warn = get("H4", source, bars, symbol)
        dfl, _, _ = get(tf, source, bars, symbol)
        dfd, _, _ = get("D1", source, 600, symbol)
        h4 = analyze(df4, "H4", dfd)
        lt = analyze(dfl, tf, dfd)
        res = build_plans(h4, lt)
except data.DataError as e:
    st.error(f"Veri alınamadı: {e}")
    st.stop()

st.title(f"🥇 XAUUSD Analiz Paneli — {sym}")
if warn:
    st.warning(warn)
if "DEMO" in sym:
    st.error("⚠️ DEMO VERİ: bu fiyatlar gerçek değil, sadece arayüzü denemek içindir. Gerçek analiz için MT5 bağlayın.")

# ------------------------------------------------------------------ karar bandı
decision = res["decision"]
color = {"AL": "#1b5e20", "SAT": "#b71c1c", "BEKLE": "#37474f"}[decision]
main = res["main"]
st.markdown(
    f"<div style='background:{color};padding:16px 22px;border-radius:12px;color:white'>"
    f"<span style='font-size:30px;font-weight:700'>KARAR: {decision}</span>"
    f"<span style='margin-left:24px;font-size:16px'>Fiyat {lt.price:.2f} · ATR({tf}) {lt.atr:.2f} · "
    f"4H: {h4.verdict} ({h4.score:+.0f}) · {tf}: {lt.verdict} ({lt.score:+.0f})</span><br>"
    f"<span style='font-size:15px'>{' '.join(res['summary'])}</span></div>", unsafe_allow_html=True)
st.write("")

tab_plan, tab_h4, tab_ltf, tab_levels, tab_mtf = st.tabs(
    ["📋 İşlem Planları", "🕓 4 Saatlik Analiz", f"⏱️ {tf} Analizi", "📏 Destek / Direnç", "🧭 Çoklu Zaman Dilimi"])


def render_components(an):
    rows = [{"Grup": c.group, "Gösterge": c.name, "Yön": ("🟢 Al" if c.score > 0.15 else "🔴 Sat" if c.score < -0.15 else "⚪ Nötr"),
             "Puan": round(c.score, 2), "Ağırlık": c.weight, "Açıklama": c.text} for c in an.components]
    gs = an.group_scores
    cols = st.columns(len(gs))
    for col, (g, v) in zip(cols, gs.items()):
        col.metric(g, f"{v:+.0f}")
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def render_analysis(an, plan=None, key=""):
    c1, c2, c3 = st.columns(3)
    c1.metric("Genel skor", f"{an.score:+.0f} / 100", an.verdict)
    c2.metric("Piyasa yapısı", an.structure.get("seq", "-"), an.structure.get("label", ""))
    c3.metric("Rejim", an.regime.split("—")[0].strip(), "")
    st.caption(an.regime)
    st.plotly_chart(build_chart(an, plan), width="stretch", key=f"chart_{key}")
    render_components(an)
    ca, cb = st.columns(2)
    with ca:
        st.subheader("Formasyonlar")
        items = [f"{c['ad']} ({'son mum' if c['bar'] == 0 else str(c['bar']) + ' mum önce'})" for c in an.candles]
        items += [d["ad"] + " — " + d["aciklama"] for d in an.divs] + [s["ad"] for s in an.shapes]
        if an.sweep: items.append(an.sweep["ad"])
        st.write("\n".join(f"- {i}" for i in items) if items else "Belirgin formasyon yok.")
    with cb:
        st.subheader("Fibonacci")
        f = an.fib
        st.write(f"Son bacak: **{'yükseliş' if f['direction'] == 'up' else 'düşüş'}** ({f['low']:.1f} → {f['high']:.1f})")
        st.write(" · ".join(f"**{k}**: {v:.1f}" for k, v in f["retracements"].items()))
        st.write("Uzantılar: " + " · ".join(f"**{k}**: {v:.1f}" for k, v in f["extensions"].items()))
        if an.fvgs:
            st.write("Dengesizlik bölgeleri (FVG): " + ", ".join(f"{g['tip']} {g['alt']:.1f}–{g['ust']:.1f}" for g in an.fvgs))


with tab_plan:
    def render_plan(p, title):
        if p is None:
            st.info("Plan üretilemedi."); return
        st.subheader(title)
        c = st.columns(6)
        c[0].metric("Yön", p.direction)
        c[1].metric("Giriş", f"{p.entry:.2f}")
        c[2].metric("Stop", f"{p.stop:.2f}", f"{p.risk:.2f} USD risk", delta_color="off")
        c[3].metric("TP1", f"{p.targets[0]:.2f}", f"{p.rr(0):.2f}R", delta_color="off")
        c[4].metric("TP2", f"{p.targets[1]:.2f}" if len(p.targets) > 1 else "-", f"{p.rr(1):.2f}R" if len(p.targets) > 1 else "", delta_color="off")
        c[5].metric("Güven", f"%{p.confidence:.0f}")
        ls = lot_size(balance, risk_pct, p.risk)
        st.info(f"📐 {balance:,.0f} USD bakiye, %{risk_pct} risk = **{ls['risk_usd']:.2f} USD** → stop mesafesi {p.risk:.2f} USD için "
                f"**{ls['lot']:.2f} lot** (1 lot = 100 ons). Giriş türü: {p.entry_type}")
        st.markdown("**Neden bu plan?**\n" + "\n".join(f"- ✅ {r}" for r in p.reasons))
        if p.warnings:
            st.markdown("**Dikkat edilecekler**\n" + "\n".join(f"- ⚠️ {w}" for w in p.warnings))
        st.markdown(f"**Geçersizlik:** {p.invalidation}")
        st.markdown("**Pozisyon yönetimi**\n" + "\n".join(f"- {m}" for m in p.management))

    if decision == "BEKLE":
        st.warning("Şu an net bir kurulum yok. Aşağıdaki iki senaryoyu **koşullu** değerlendir: tetiklenirse (fiyat giriş bölgesine gelip onay mumu verirse) geçerli olur.")
    render_plan(res["main"], "🎯 Ana plan" if decision != "BEKLE" else "🥇 En güçlü aday senaryo")
    if res["alt"]:
        with st.expander("Alternatif / ters senaryo"):
            render_plan(res["alt"], "🔁 Alternatif plan")
    st.plotly_chart(build_chart(lt, res["main"]), width="stretch", key="chart_plan")

with tab_h4:
    st.caption("4 saatlik grafik ana yönü (büyük resmi) belirler.")
    render_analysis(h4, key="h4")

with tab_ltf:
    st.caption(f"{tf} grafiği giriş zamanlamasını belirler.")
    render_analysis(lt, res["main"], key="ltf")

with tab_levels:
    price = lt.price
    for an, ttl in ((h4, "4H"), (lt, tf)):
        st.subheader(f"{ttl} seviyeleri (güç 0–10)")
        rows = [{"Seviye": round(L.price, 2), "Tür": "🟢 Destek" if L.kind == "support" else "🔴 Direnç",
                 "Güç": round(L.strength, 1), "Uzaklık (ATR)": round(abs(L.price - price) / an.atr, 1),
                 "Kaynaklar": ", ".join(L.sources)} for L in sorted(an.levels, key=lambda x: -x.price)]
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

with tab_mtf:
    st.caption("Tüm zaman dilimlerinin tek bakışta özeti (trend uyumu için).")
    rows = []
    for t in ["M15", "H1", "H4", "D1"]:
        try:
            dft, _, _ = get(t, source, bars, symbol)
            a_ = h4 if t == "H4" else lt if t == tf else analyze(dft, t, dfd)
            rows.append({"Zaman dilimi": t, "Skor": round(a_.score), "Karar": a_.verdict, "Yapı": a_.structure.get("seq", "-"),
                         "Rejim": a_.regime.split("—")[0], **{g: round(v) for g, v in a_.group_scores.items()}})
        except Exception as e:  # noqa: BLE001
            rows.append({"Zaman dilimi": t, "Karar": f"hata: {e}"})
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
