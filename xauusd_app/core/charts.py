"""Plotly grafik: mum + EMA + seviyeler + plan çizgileri + alt panellerde RSI/MACD."""
from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .analysis import Analysis
from .plan import Plan


def build_chart(an: Analysis, plan: Plan | None = None, bars: int = 150, show_levels: bool = True) -> go.Figure:
    d = an.df.tail(bars)
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.02,
                        row_heights=[0.62, 0.19, 0.19])
    fig.add_trace(go.Candlestick(x=d.index, open=d["open"], high=d["high"], low=d["low"], close=d["close"],
                                 name="XAUUSD", increasing_line_color="#26a69a", decreasing_line_color="#ef5350"), 1, 1)
    for col, color in (("ema20", "#ffb300"), ("ema50", "#42a5f5"), ("ema200", "#ab47bc")):
        fig.add_trace(go.Scatter(x=d.index, y=d[col], name=col.upper(), line=dict(width=1.2, color=color)), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["bb_up"], line=dict(width=0.6, color="rgba(150,150,150,.5)"), name="BB üst", showlegend=False), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["bb_lo"], line=dict(width=0.6, color="rgba(150,150,150,.5)"), name="BB alt",
                             fill="tonexty", fillcolor="rgba(150,150,150,.07)", showlegend=False), 1, 1)

    if show_levels:
        lo_v, hi_v = d["low"].min(), d["high"].max()
        shown = [L for L in an.levels if lo_v - an.atr <= L.price <= hi_v + an.atr]
        shown = sorted(shown, key=lambda L: -L.strength)[:8]
        for L in shown:
            col = "rgba(38,166,154,{a})" if L.kind == "support" else "rgba(239,83,80,{a})"
            fig.add_hrect(y0=L._lo, y1=L._hi, fillcolor=col.format(a=0.03 + 0.006 * L.strength), line_width=0, row=1, col=1)
            fig.add_hline(y=L.price, line=dict(color=col.format(a=0.55), width=1, dash="dot"), row=1, col=1,
                          annotation_text=f"{L.price:.1f} ({L.strength:.0f})", annotation_position="right",
                          annotation_font_size=10)
    for g in an.fvgs:
        c = "rgba(38,166,154,.18)" if g["yon"] > 0 else "rgba(239,83,80,.18)"
        fig.add_hrect(y0=g["alt"], y1=g["ust"], fillcolor=c, line_width=0, row=1, col=1)

    if plan is not None:
        fig.add_hline(y=plan.entry, line=dict(color="#fdd835", width=2), row=1, col=1,
                      annotation_text=f"GİRİŞ {plan.entry:.1f}", annotation_position="left")
        fig.add_hline(y=plan.stop, line=dict(color="#ff1744", width=2), row=1, col=1,
                      annotation_text=f"SL {plan.stop:.1f}", annotation_position="left")
        for i, t in enumerate(plan.targets, 1):
            fig.add_hline(y=t, line=dict(color="#00e676", width=2), row=1, col=1,
                          annotation_text=f"TP{i} {t:.1f}", annotation_position="left")

    fig.add_trace(go.Scatter(x=d.index, y=d["rsi"], name="RSI", line=dict(color="#ffa726", width=1.3)), 2, 1)
    for y in (30, 70):
        fig.add_hline(y=y, line=dict(color="gray", width=0.6, dash="dash"), row=2, col=1)
    fig.add_trace(go.Bar(x=d.index, y=d["macd_hist"], name="MACD hist",
                         marker_color=["#26a69a" if v >= 0 else "#ef5350" for v in d["macd_hist"].fillna(0)]), 3, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["macd"], name="MACD", line=dict(width=1, color="#42a5f5")), 3, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["macd_sig"], name="Sinyal", line=dict(width=1, color="#ff7043")), 3, 1)

    lo, hi = d["low"].min(), d["high"].max()
    pad = (hi - lo) * 0.05
    fig.update_yaxes(range=[lo - pad, hi + pad], row=1, col=1)
    fig.update_layout(height=760, template="plotly_dark", xaxis_rangeslider_visible=False,
                      margin=dict(l=10, r=80, t=30, b=10), legend=dict(orientation="h", y=1.03),
                      title=f"XAUUSD {an.tf}")
    return fig
