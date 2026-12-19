"""Streamlit app: Stepped Lifecycle Retirement Portfolio.

Presentation layer only. Every number comes from strategy.py, the same code as
the Colab notebook, so with the default settings (age 25 or 45, 5 bps) the app
reproduces the prospectus figures. (The first, simpler interface is in the
repository's first commit.)

Run locally:   streamlit run app.py
"""
import math
import os
import textwrap

import altair as alt
import pandas as pd
import streamlit as st

import strategy as S

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT_DIR = os.path.join(APP_DIR, "data")
REPO_URL = "https://github.com/veronicapetrelli/ct-lifecycle-retirement-portfolio"
GROUP = "CT"
MEMBERS = ["Elena Gobbo", "Luca Bortolato", "Luca Cortellese", "Nicholas Simonetta", "Veronica Irma Petrelli"]
OFFICIAL_SERIES = S.ASSETS + [S.TDF_BY_START_AGE[25], S.TDF_BY_START_AGE[45], S.MARKET_TICKER, "RF"]
START_USD = S.INITIAL_INVESTMENT_USD

ETF_INFO = {  # ticker: (sleeve, fund name, what it gives the investor)
    "VTI": ("Growth", "Vanguard Total Stock Market ETF", "US stocks, large to small companies"),
    "EFA": ("Growth", "iShares MSCI EAFE ETF", "Stocks of developed markets outside North America"),
    "EEM": ("Growth", "iShares MSCI Emerging Markets ETF", "Stocks of emerging markets"),
    "VNQ": ("Growth", "Vanguard Real Estate ETF", "US listed real estate (REITs)"),
    "AGG": ("Defensive", "iShares Core US Aggregate Bond ETF", "US investment-grade bonds"),
    "TIP": ("Defensive", "iShares TIPS Bond ETF", "US Treasury bonds protected against inflation"),
    "GLD": ("Gold", "SPDR Gold Shares", "Physical gold"),
}

st.set_page_config(page_title="Lifecycle Retirement Portfolio", page_icon=":material/savings:",
                   layout="wide", initial_sidebar_state="collapsed")


# ============================================================================ colours
# One palette for both light and dark themes (Streamlit does not reliably report the active theme to the
# script). Series colours validated for colour-vision deficiency, all pairs, on light and dark surfaces.
# Text, values and labels use the theme's own text colour; colour only marks identity.
C = {"port": "#2a78d6", "bench": "#e2622d", "mkt": "#8b8a85",            # portfolio / benchmark fund / S&P 500
     "growth": "#2a78d6", "def": "#1aa673", "gold": "#c48600",           # allocation blocks
     "good": "#2b9a4f", "bad": "#d64541", "band": "#8b8a85"}

st.html(f"""
<style>
:root {{ --good:{C['good']}; --bad:{C['bad']}; }}
.block-container {{ max-width: 1180px; padding-top: 4.2rem; padding-bottom: 3rem; }}
.kicker {{ font-size: .74rem; font-weight: 600; letter-spacing: .09em; text-transform: uppercase; opacity: .6; }}
.title {{ font-size: 2.15rem; font-weight: 700; line-height: 1.15; letter-spacing: -.015em; margin: .3rem 0 .5rem; }}
.lede {{ font-size: 1.05rem; line-height: 1.55; opacity: .85; max-width: 58rem; margin: 0; }}
.steps {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .8rem; margin: 1.1rem 0 .2rem; }}
.step {{ border: 1px solid rgba(128,128,128,.25); border-radius: .6rem; padding: .75rem .9rem; }}
.step b {{ display: block; font-size: .92rem; margin-bottom: .2rem; }}
.step span {{ font-size: .86rem; line-height: 1.45; opacity: .8; }}
.step .n {{ display: inline-block; width: 1.35rem; height: 1.35rem; line-height: 1.35rem; text-align: center;
            border-radius: 50%; font-size: .75rem; font-weight: 700; margin-right: .35rem;
            background: rgba(128,128,128,.16); opacity: 1; }}
.notice {{ font-size: .84rem; opacity: .78; margin: .55rem 0 .2rem; display: flex; gap: .45rem; align-items: center; }}
.live {{ width: .5rem; height: .5rem; border-radius: 50%; background: var(--good); display: inline-block; }}
.section-label {{ font-size: .74rem; font-weight: 600; letter-spacing: .09em; text-transform: uppercase;
                  opacity: .6; margin: 1.6rem 0 .3rem; }}
.summary {{ border-left: 3px solid {C['port']}; padding: .2rem 0 .2rem 1rem; font-size: 1.02rem;
            line-height: 1.6; margin: .2rem 0 1rem; max-width: 62rem; }}
.kpi-v {{ font-size: 1.7rem; font-weight: 650; line-height: 1.15; font-variant-numeric: tabular-nums;
          display: flex; align-items: center; gap: .45rem; white-space: nowrap; }}
.dot {{ width: .62rem; height: .62rem; border-radius: 50%; display: inline-block; flex: none; }}
.dash {{ width: .95rem; display: inline-block; border-top: 2px dashed; flex: none; opacity: .9; }}
.chip {{ display: inline-block; font-size: .78rem; font-weight: 600; padding: .14rem .5rem; border-radius: 999px;
         margin-top: .45rem; line-height: 1.35; }}
.kpi-legend {{ font-size: .84rem; line-height: 1.75; opacity: .8; margin: .35rem 0 1.1rem; max-width: 62rem; }}
.kpi-legend .chip {{ margin-top: 0; font-size: .74rem; padding: .05rem .45rem; }}
.chip.good {{ color: var(--good); background: color-mix(in srgb, var(--good) 13%, transparent); }}
.chip.bad {{ color: var(--bad); background: color-mix(in srgb, var(--bad) 12%, transparent); }}
.chip.neutral {{ background: rgba(128,128,128,.15); }}
.legend-row {{ display: flex; flex-wrap: wrap; gap: 1.1rem; font-size: .86rem; margin: .1rem 0 .2rem; }}
.legend-row span {{ display: inline-flex; align-items: center; gap: .4rem; }}
.tbl-wrap {{ overflow-x: auto; }}
table.mt {{ width: 100%; border-collapse: collapse; font-size: .9rem; min-width: 760px; }}
table.mt th {{ text-align: right; font-weight: 600; padding: .55rem .6rem; border-bottom: 2px solid rgba(128,128,128,.35);
               white-space: nowrap; }}
table.mt th:first-child, table.mt td:first-child, table.mt th:last-child, table.mt td:last-child {{ text-align: left; }}
table.mt td {{ padding: .5rem .6rem; border-bottom: 1px solid rgba(128,128,128,.18); text-align: right;
               font-variant-numeric: tabular-nums; vertical-align: top; }}
table.mt td.port {{ font-weight: 650; }}
table.mt td.desc {{ font-size: .82rem; opacity: .75; line-height: 1.4; min-width: 260px; width: 44%; }}
table.mt td:first-child {{ min-width: 190px; }}
table.mt tr.grp td {{ font-size: .72rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
                      opacity: .6; padding-top: 1rem; border-bottom: 1px solid rgba(128,128,128,.3); text-align: left; }}
.muted {{ opacity: .72; font-size: .86rem; }}
/* All charts: no "Show data" button (tables keep their own toolbar) */
[data-testid="stTooltipHoverTarget"]:has(> button[aria-label="Show data"]) {{ display: none !important; }}
.bb-desk {{ display: block; max-width: 1080px; margin: .3rem auto .2rem; }}
.bb-mob {{ display: none; }}
.bb-card {{ border: 1px solid rgba(128,128,128,.25); border-radius: .6rem; padding: .7rem .85rem; margin-bottom: .6rem; }}
.bb-head {{ display: flex; justify-content: space-between; font-weight: 700; font-size: 1rem; }}
.bb-desc {{ font-size: .88rem; opacity: .8; line-height: 1.45; margin: .25rem 0 .4rem; }}
.bb-etf {{ display: flex; justify-content: space-between; gap: .6rem; font-size: .85rem; padding: .2rem 0;
           border-top: 1px solid rgba(128,128,128,.18); }}
@media (max-width: 760px) {{ .bb-desk {{ display: none; }} .bb-mob {{ display: block; }} }}
.mgrid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .9rem; margin: .3rem 0 1.6rem; }}
.mcard {{ border: 1px solid rgba(128,128,128,.25); border-radius: .6rem; padding: .9rem 1.05rem; }}
.mtitle {{ font-weight: 700; font-size: .98rem; margin-bottom: .4rem; }}
.mcard ul {{ margin: 0; padding-left: 1.1rem; font-size: .9rem; line-height: 1.5; }}
.mcard li {{ margin: .18rem 0; }}
.mcard code, .mfoot code {{ font-size: .82rem; }}
.msub {{ font-size: .8rem; opacity: .7; margin: .6rem 0 .25rem; }}
.mnote {{ font-size: .8rem; opacity: .7; margin-top: .45rem; line-height: 1.4; }}
table.mgp {{ border-collapse: collapse; width: 100%; font-size: .84rem; font-variant-numeric: tabular-nums; }}
table.mgp td {{ text-align: center; padding: .2rem 0; border-bottom: 1px solid rgba(128,128,128,.18); }}
table.mgp tr.mgp-age td {{ opacity: .65; font-size: .76rem; }}
.mchips {{ display: flex; flex-wrap: wrap; gap: .35rem; margin: .3rem 0 .45rem 1.1rem; }}
.mchip {{ font-size: .8rem; padding: .12rem .5rem; border-radius: 999px; background: rgba(128,128,128,.14);
          white-space: nowrap; }}
.lgrid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
.lcard {{ padding: .75rem .9rem; }}
.lcard .mtitle {{ font-size: .9rem; margin-bottom: .2rem; }}
.ltext {{ font-size: .86rem; line-height: 1.5; opacity: .82; }}
.mfoot {{ padding-top: 1rem; border-top: 1px solid rgba(128,128,128,.25); gap: 2rem; }}
.mfoot .mtitle {{ font-size: .8rem; letter-spacing: .08em; text-transform: uppercase; opacity: .65; }}
@media (max-width: 760px) {{ .mgrid, .lgrid {{ grid-template-columns: 1fr; }} .mfoot {{ gap: 1rem; }} }}
.foot {{ font-size: .8rem; opacity: .6; margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid rgba(128,128,128,.25); }}
@media (max-width: 720px) {{
  .steps {{ grid-template-columns: 1fr; }}
  .title {{ font-size: 1.7rem; }}
  .block-container {{ padding-top: 3.6rem; }}
}}
</style>
""")


# ============================================================================ data
@st.cache_data(ttl=12 * 3600, show_spinner="Downloading prices (Yahoo Finance) and T-bill rates (FRED)...")
def load_live():
    prices, _ = S.download_prices()
    tb3ms = S.download_risk_free()
    return prices, tb3ms


@st.cache_data(show_spinner=False)
def load_snapshot():
    return S.load_snapshot(SNAPSHOT_DIR)


def load_panel():
    """Versioned snapshot by default: the sample is fixed (July 2006 to October 2026), so it opens at once.

    APP_DATA_SOURCE=live downloads the same sample again from Yahoo Finance and FRED; if that fails or is
    incomplete, the app uses the snapshot and says so.
    """
    if os.environ.get("APP_DATA_SOURCE") != "live":
        prices, tb3ms, meta = load_snapshot()
        return S.build_return_panel(prices, tb3ms), "snapshot", meta
    try:
        prices, tb3ms = load_live()
        panel = S.build_return_panel(prices, tb3ms)
        if len(panel) != 244 or panel[OFFICIAL_SERIES].isna().any().any():
            raise ValueError("live data incomplete for the official sample")
        return panel, "live", None
    except Exception as err:  # Yahoo often rate-limits cloud servers
        prices, tb3ms, meta = load_snapshot()
        meta = dict(meta, reason=f"{type(err).__name__}: {err}"[:200])
        return S.build_return_panel(prices, tb3ms), "snapshot", meta


@st.cache_data(show_spinner=False)
def compute(panel, start_age, cost_bps):
    return S.run_case(panel, start_age, cost_bps=cost_bps)


# ============================================================================ formatting helpers
def pct(v, d=1):
    return "–" if pd.isna(v) else f"{100 * v:.{d}f}%"


def usd(v):
    return f"USD {v:,.0f}"


def num(v, d=2):
    return "–" if pd.isna(v) else f"{v:.{d}f}"


def months_label(n):
    y, m = divmod(int(n), 12)
    return f"{y} years" + (f" and {m} months" if m else "")


def compare_chip(diff, good_if_positive, text_up, text_down, eps):
    """Coloured chip; the wording always says which way the difference goes (never colour alone)."""
    if abs(diff) < eps:
        return '<span class="chip neutral">≈ about the same</span>'
    up = diff > 0
    cls = "good" if up == good_if_positive else "bad"
    arrow = "▲" if up else "▼"
    return f'<span class="chip {cls}">{arrow} {text_up if up else text_down}</span>'


def swatch(key, dashed=False):
    if dashed:
        return f'<span class="dash" style="border-color:{C[key]}"></span>'
    return f'<span class="dot" style="background:{C[key]}"></span>'


# ============================================================================ building blocks (donut + callouts)
BLOCK_TEXT = {
    "growth": ("Growth assets", "Stocks and real estate: the engine of long-term growth, but they can fall sharply."),
    "def": ("Defensive assets", "High-quality and inflation-protected bonds: steadier, they cushion stock-market falls."),
    "gold": ("Gold", "A diversifier that often behaves differently from stocks and bonds. Fixed at 5% at every age."),
}


def share_txt(v):
    return f"{round(100 * v + 1e-9, 1):.1f}%"


def _pt(cx, cy, r, a):
    t = math.radians(a)
    return cx + r * math.sin(t), cy - r * math.cos(t)


def _ring(cx, cy, R, r, a0, a1):
    """Donut segment between angles a0 < a1 (degrees, clockwise from 12 o'clock)."""
    big = 1 if a1 - a0 > 180 else 0
    (x0, y0), (x1, y1) = _pt(cx, cy, R, a0), _pt(cx, cy, R, a1)
    (x2, y2), (x3, y3) = _pt(cx, cy, r, a1), _pt(cx, cy, r, a0)
    return (f"M{x0:.2f},{y0:.2f} A{R},{R} 0 {big} 1 {x1:.2f},{y1:.2f} L{x2:.2f},{y2:.2f} "
            f"A{r},{r} 0 {big} 0 {x3:.2f},{y3:.2f} Z")


def _segments(shares):
    """Gold centred at about 5 o'clock; growth follows clockwise, defensive closes the circle.
    This keeps growth on the left and defensive / gold on the right for every age."""
    gold = 360 * shares["gold"]
    a = 150 - gold / 2
    out = {}
    for key in ["gold", "growth", "def"]:
        span = 360 * shares[key]
        out[key] = (a, a + span)
        a += span
    return out


def building_blocks_html(end_age, g):
    shares = {"growth": (1 - S.GOLD_WEIGHT) * g, "def": (1 - S.GOLD_WEIGHT) * (1 - g), "gold": S.GOLD_WEIGHT}
    mixes = {"growth": S.GROWTH_WEIGHTS, "def": S.DEFENSIVE_WEIGHTS, "gold": {S.GOLD_TICKER: 1.0}}
    segs = _segments(shares)
    W, cx, R, r, bw, pad, lh = 1000, 500, 128, 80, 286, 18, 21

    def box_lines(key):
        title, desc = BLOCK_TEXT[key]
        rows = [("title", title, share_txt(shares[key]))]
        rows += [("desc", ln, "") for ln in textwrap.wrap(desc, 36)]
        rows.append(("gap", "", ""))
        for t, wt in mixes[key].items():
            for i, ln in enumerate(textwrap.wrap(ETF_INFO[t][2], 29)):
                rows.append(("etf" if i == 0 else "etf2", f"{t}|{ln}" if i == 0 else ln,
                             share_txt(shares[key] * wt) if i == 0 else ""))
        return rows

    def box_height(rows):
        return 2 * pad + sum({"title": 34, "gap": 10}.get(k, lh) for k, _, _ in rows)

    rows = {k: box_lines(k) for k in shares}
    hts = {k: box_height(v) for k, v in rows.items()}
    top_def = 16
    top_gold = max(top_def + hts["def"] + 26, 262)
    H = max(hts["growth"] + 32, top_gold + hts["gold"] + 16, 2 * (R + 70))
    cy = H / 2
    pos = {"growth": (10, cy - hts["growth"] / 2), "def": (W - bw - 10, top_def), "gold": (W - bw - 10, top_gold)}

    svg = [f'<svg viewBox="0 0 {W} {H:.0f}" width="100%" role="img" aria-label="Portfolio split today: '
           + ", ".join(f"{BLOCK_TEXT[k][0]} {share_txt(v)}" for k, v in shares.items())
           + '" style="font-family:inherit;color:inherit;overflow:visible">', "<defs>"]
    for k in shares:
        svg.append(f'<marker id="bb-arrow-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
                   f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{C[k]}"/></marker>')
    svg.append("</defs>")
    # donut
    for k, (a0, a1) in segs.items():
        gap = 1.0 if a1 - a0 > 4 else 0.3
        svg.append(f'<path d="{_ring(cx, cy, R, r, a0 + gap, a1 - gap)}" fill="{C[k]}"><title>'
                   f'{BLOCK_TEXT[k][0]}: {share_txt(shares[k])}</title></path>')
    svg.append(f'<text x="{cx}" y="{cy - 4:.1f}" text-anchor="middle" font-size="30" font-weight="700" '
               f'fill="currentColor">Age {end_age}</text>')
    svg.append(f'<text x="{cx}" y="{cy + 22:.1f}" text-anchor="middle" font-size="15" fill="currentColor" '
               f'fill-opacity=".65">target mix today</text>')
    # boxes + arrows
    for k, lines in rows.items():
        x0, y0 = pos[k]
        svg.append(f'<rect x="{x0}" y="{y0:.1f}" width="{bw}" height="{hts[k]:.1f}" rx="12" fill="none" '
                   f'stroke="currentColor" stroke-opacity=".22"/>')
        y = y0 + pad
        title_mid = None
        for kind, text, right in lines:
            if kind == "title":
                title_mid = y + 13
                svg.append(f'<circle cx="{x0 + pad + 7}" cy="{title_mid:.1f}" r="7" fill="{C[k]}"/>')
                svg.append(f'<text x="{x0 + pad + 22}" y="{y + 20:.1f}" font-size="18" font-weight="700" '
                           f'fill="currentColor">{text}</text>')
                svg.append(f'<text x="{x0 + bw - pad}" y="{y + 21:.1f}" text-anchor="end" font-size="22" '
                           f'font-weight="700" fill="currentColor">{right}</text>')
                y += 34
            elif kind == "desc":
                svg.append(f'<text x="{x0 + pad}" y="{y + 15:.1f}" font-size="14.5" fill="currentColor" '
                           f'fill-opacity=".8">{text}</text>')
                y += lh
            elif kind == "gap":
                svg.append(f'<line x1="{x0 + pad}" x2="{x0 + bw - pad}" y1="{y + 5:.1f}" y2="{y + 5:.1f}" '
                           f'stroke="currentColor" stroke-opacity=".18"/>')
                y += 10
            else:
                if kind == "etf":
                    t, rest = text.split("|")
                    svg.append(f'<text x="{x0 + pad}" y="{y + 15:.1f}" font-size="14" fill="currentColor">'
                               f'<title>{t}: {ETF_INFO[t][1]}</title>'
                               f'<tspan font-weight="700">{t}</tspan><tspan dx="6" fill-opacity=".8">{rest}</tspan></text>')
                    svg.append(f'<text x="{x0 + bw - pad}" y="{y + 15:.1f}" text-anchor="end" font-size="14" '
                               f'font-weight="600" fill="currentColor">{right}</text>')
                else:
                    svg.append(f'<text x="{x0 + pad + 37}" y="{y + 15:.1f}" font-size="14" fill="currentColor" '
                               f'fill-opacity=".8">{text}</text>')
                y += lh
        # arrow: from the middle of the slice, a short radial step, then straight to the side of its box
        a0, a1 = segs[k]
        mid = (a0 + a1) / 2
        sx, sy = _pt(cx, cy, R + 6, mid)
        kx, ky = _pt(cx, cy, R + 22, mid)
        ey = min(max(ky, y0 + 22), y0 + hts[k] - 22)
        ex = x0 + bw + 4 if k == "growth" else x0 - 4
        svg.append(f'<path d="M{sx:.1f},{sy:.1f} L{kx:.1f},{ky:.1f} L{ex:.1f},{ey:.1f}" fill="none" '
                   f'stroke="{C[k]}" stroke-width="2" stroke-linejoin="round" marker-end="url(#bb-arrow-{k})"/>')
        svg.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="3.5" fill="{C[k]}"/>')
    svg.append("</svg>")

    # narrow screens: small donut above, the three explanations stacked below (no arrows)
    mob_donut = ('<svg viewBox="0 0 240 240" width="190" style="display:block;margin:0 auto .6rem">'
                 + "".join(f'<path d="{_ring(120, 120, 110, 68, a0 + 1, a1 - 1)}" fill="{C[k]}"/>'
                           for k, (a0, a1) in segs.items())
                 + f'<text x="120" y="122" text-anchor="middle" font-size="24" font-weight="700" '
                   f'fill="currentColor">Age {end_age}</text>'
                 + '<text x="120" y="144" text-anchor="middle" font-size="12" fill="currentColor" '
                   'fill-opacity=".65">target mix today</text></svg>')
    cards = ""
    for k in shares:
        title, desc = BLOCK_TEXT[k]
        etfs = "".join(f'<div class="bb-etf" title="{t}: {ETF_INFO[t][1]}"><span><b>{t}</b> · {ETF_INFO[t][2]}</span>'
                       f'<span>{share_txt(shares[k] * wt)}</span></div>'
                       for t, wt in mixes[k].items())
        cards += (f'<div class="bb-card" style="border-left:4px solid {C[k]}"><div class="bb-head">'
                  f'<span>{title}</span><span>{share_txt(shares[k])}</span></div>'
                  f'<div class="bb-desc">{desc}</div>{etfs}</div>')
    return (f'<div class="bb-desk">{"".join(svg)}</div>'
            f'<div class="bb-mob">{mob_donut}{cards}</div>')


# ============================================================================ chart helpers
# Chart menu (⋯) reduced to "Save as PNG" (read by vega-embed from the spec's usermeta).
PNG_ONLY = {"embedOptions": {"actions": {"export": {"png": True, "svg": False}, "source": False,
                                          "compiled": False, "editor": False}}}


def _x_time(zoom=False):
    # zoomable charts use Vega's automatic multi-scale labels (years, then months when zoomed in)
    axis = alt.Axis(labelOverlap=True, grid=False) if zoom else alt.Axis(format="%Y", labelOverlap=True, grid=False)
    return alt.X("Date:T", title=None, axis=axis)


def series_lines(wide, names, y_title, y_fmt, end_labels=None, baseline=None, bands=None, height=360, zoom=False):
    """Multi-series line chart: portfolio, benchmark fund and (optional) S&P 500.

    zoom=True: shift + mouse wheel zooms both axes, drag pans, double-click resets.

    wide: DataFrame indexed by date with columns among 'p', 'b', 'm'.
    names: display names for those keys."""
    keys = [k for k in ["p", "b", "m"] if k in wide.columns]
    df = wide[keys].copy()
    df.index.name = "Date"
    df = df.reset_index()
    long = df.melt("Date", var_name="key", value_name="value").dropna()
    long["Series"] = long["key"].map(names)
    dom = [names[k] for k in keys]
    col = {"p": C["port"], "b": C["bench"], "m": C["mkt"]}
    dash = {"p": [1, 0], "b": [1, 0], "m": [5, 4]}
    wid = {"p": 2.6, "b": 2.0, "m": 1.6}

    enc_color = alt.Color("Series:N", scale=alt.Scale(domain=dom, range=[col[k] for k in keys]),
                          legend=alt.Legend(orient="top", title=None, symbolType="stroke", symbolStrokeWidth=3,
                                            labelFontSize=12, columnPadding=18))
    y_axis = alt.Axis(format=y_fmt, grid=True)
    base = alt.Chart(long).encode(x=_x_time(zoom), y=alt.Y("value:Q", title=y_title, axis=y_axis))
    lines = base.mark_line(interpolate="linear", clip=zoom).encode(
        color=enc_color,
        strokeDash=alt.StrokeDash("Series:N", scale=alt.Scale(domain=dom, range=[dash[k] for k in keys]), legend=None),
        strokeWidth=alt.StrokeWidth("Series:N", scale=alt.Scale(domain=dom, range=[wid[k] for k in keys]), legend=None))

    hover = alt.selection_point(fields=["Date"], nearest=True, on="pointerover", clear="pointerout", empty=False)
    tooltip = [alt.Tooltip("Date:T", title="Month", format="%b %Y")]
    tip_fmt = ".1%" if y_fmt.endswith("%") else y_fmt          # one decimal in tooltips for percentages
    tooltip += [alt.Tooltip(f"{k}:Q", title=names[k], format=tip_fmt) for k in keys]
    rule = alt.Chart(df).mark_rule(color="#888888", strokeWidth=1, clip=zoom).encode(
        x="Date:T", opacity=alt.condition(hover, alt.value(0.55), alt.value(0)), tooltip=tooltip).add_params(hover)
    dots = base.mark_point(filled=True, size=60, clip=zoom).encode(
        color=alt.Color("Series:N", scale=alt.Scale(domain=dom, range=[col[k] for k in keys]), legend=None),
        opacity=alt.condition(hover, alt.value(1), alt.value(0)))

    layers = []
    if bands is not None:
        band_df, label_y = bands
        layers.append(alt.Chart(band_df).mark_rect(color=C["band"], opacity=0.13, clip=zoom).encode(x="start:T", x2="end:T"))
        layers.append(alt.Chart(band_df).mark_text(align="left", baseline="bottom", dx=3, dy=-4, fontSize=11,
                                                   opacity=0.75, clip=zoom).encode(x="start:T", y=alt.YDatum(label_y, title=y_title, axis=y_axis),
                                                                        text="label:N"))
    if baseline is not None:
        layers.append(alt.Chart(pd.DataFrame({"y": [baseline]})).mark_rule(color="#888888", strokeDash=[2, 2],
                                                                            opacity=0.7, clip=zoom).encode(y="y:Q"))
    if zoom:   # plain scrolling keeps scrolling the page; shift + wheel zooms the chart
        lines = lines.add_params(alt.selection_interval(bind="scales", zoom="wheel![event.shiftKey]"))
    layers += [lines, rule, dots]
    if end_labels:
        last = long.sort_values("Date").groupby("key").tail(1).copy()
        last["label"] = last["value"].map(end_labels)
        for k in keys:   # one layer per series with a fixed colour, so the shared colour legend is untouched
            layers.append(alt.Chart(last[last["key"] == k]).mark_text(
                align="left", dx=7, fontSize=12, fontWeight=700, color=col[k]).encode(
                x="Date:T", y="value:Q", text="label:N"))
    return alt.layer(*layers).properties(height=height, padding={"right": 64 if end_labels else 8},
                                         usermeta=PNG_ONLY)


# ============================================================================ state & controls
if "age" not in st.session_state:
    st.session_state.age = 25
if "cost" not in st.session_state:
    st.session_state.cost = 5
st.session_state.setdefault("_age_prev", st.session_state.age)


def keep_age():
    """Segmented controls can be de-selected; keep the last valid age instead."""
    if st.session_state.get("age") is None:
        st.session_state.age = st.session_state._age_prev
    st.session_state._age_prev = st.session_state.age


def set_official(age):
    st.session_state.age = age
    st.session_state._age_prev = age
    st.session_state.cost = 5


panel, source, meta = load_panel()

# ============================================================================ header
st.html(f"""
<div class="kicker">2270 Financial Modeling · Nova SBE · Group {GROUP}</div>
<div class="title">Stepped Lifecycle Retirement Portfolio</div>
<p class="lede">A retirement portfolio for a young US investor saving in an IRA (Individual Retirement Account). It holds
seven low-cost ETFs and follows a simple, transparent rule: invest mostly for growth while young, then move step by step
into bonds as retirement gets closer.</p>
<div class="steps">
  <div class="step"><b><span class="n">1</span>What it holds</b><span>Stocks and real estate for growth, bonds for
  stability, and 5% gold as a diversifier, across seven ETFs.</span></div>
  <div class="step"><b><span class="n">2</span>How it changes</b><span>Every five years of age the share in growth
  assets falls a step (over the whole path, from 95% down to 30% of the non-gold part): the
  "glide path".</span></div>
  <div class="step"><b><span class="n">3</span>How it is managed</b><span>Once a year, at the end of June, the
  portfolio is brought back to its target. In between, weights drift with the markets.</span></div>
</div>
""")
if source == "live":
    st.html('<div class="notice"><span class="live"></span>Live market data from Yahoo Finance and FRED, '
            'refreshed every 12 hours. Sample: July 2006 to October 2026.</div>')
else:
    snap_day = pd.Timestamp(meta["created_utc"][:10]).strftime("%d %b %Y")
    if "reason" in meta:                                        # live data requested but not available
        st.info(f"Showing the **saved data snapshot of {snap_day}** (July 2006 to October 2026), the same data used "
                f"for the prospectus. The live download (Yahoo Finance, FRED) was not available just now; results are "
                f"unaffected.", icon=":material/database:")
    else:
        st.html(f'<div class="notice">Yahoo Finance and FRED data, saved on {snap_day}. '
                f'Sample: July 2006 to October 2026.</div>')

with st.expander("New here? How to use this app", icon=":material/help:"):
    st.markdown(
        "1. **Choose a scenario** below: the investor's age in July 2006 and the trading cost. "
        "Everything on the page updates immediately.\n"
        "2. **Read the results**: the summary and the five headline figures compare our portfolio "
        f"({swatch('port')} blue) with a real Vanguard target-date fund ({swatch('bench')} orange), the natural "
        "ready-made alternative for the same investor.\n"
        "3. **Dig deeper** in the tabs: growth over time, what the portfolio holds, risk in market crises, the full "
        "table of performance measures (with explanations) and the methodology.\n\n"
        "Hover over any chart to see exact values, and over the ⓘ icons for definitions. "
        "The two buttons restore the cases presented in the prospectus.", unsafe_allow_html=True)

# ---------------------------------------------------------------- scenario panel
st.html('<div class="section-label">Your scenario</div>')
with st.container(border=True):
    c_age, c_cost, c_preset = st.columns([1.25, 1.1, 0.85], gap="large")
    with c_age:
        st.segmented_control(
            "Investor's age in July 2006", options=list(S.TDF_BY_START_AGE), key="age", on_change=keep_age,
            format_func=lambda a: f"{a}",
            help="All scenarios use the same market period (July 2006 to October 2026). A different starting age "
                 "means a different 20-year stretch of the glide path: a 25-year-old stays mostly in growth assets, "
                 "a 45-year-old moves towards bonds. The benchmark changes accordingly to the Vanguard target-date "
                 "fund for someone retiring at 65.")
    age = int(st.session_state.age if st.session_state.age is not None else st.session_state._age_prev)
    cost = float(st.session_state.cost)
    case = compute(panel, age, cost)
    tdf = case["tdf"]
    end_age = case["end_age"]
    g0, g1 = S.stepped_growth_share(age), S.stepped_growth_share(end_age)
    with c_age:
        st.caption(f"Ages **{age} → {end_age}** over the period. Growth assets go from **{g0:.0%} to {g1:.0%}** of "
                   f"the non-gold part. Compared with **{tdf}** ({S.TDF_NAMES[tdf]}).")
    with c_cost:
        st.slider("Trading cost at each yearly rebalancing", 0, 15, step=1, key="cost", format="%d bps",
                  help="Cost charged on the share of the portfolio bought and sold each June (one-way turnover). "
                       "1 bp = 0.01%, so at 5 bps trading USD 10,000 costs USD 5. The benchmark fund and the index "
                       "pay no extra cost here: their fees are already in their prices.")
        no_cost = compute(panel, age, 0.0)
        drag = (no_cost["metrics"].loc["Final value of USD 10,000", "Portfolio"]
                - case["metrics"].loc["Final value of USD 10,000", "Portfolio"])
        if cost == 0:
            st.caption("No trading costs applied.")
        else:
            st.caption(f"Over 20 years the portfolio pays about **{usd(START_USD * case['total_cost'])}** in trading "
                       f"costs per USD 10,000, lowering the final value by **{usd(drag)}**. "
                       "Rebalancing once a year keeps trading small.")
    with c_preset:
        st.markdown("**Prospectus cases**", help="Restore the two backtests presented in the prospectus "
                                                 "(5 bps trading cost).")
        b1, b2 = st.columns(2)
        b1.button("Age 25", on_click=set_official, args=(25,), width="stretch", help="Backtest 1: ages 25 to 45, vs VTIVX")
        b2.button("Age 45", on_click=set_official, args=(45,), width="stretch", help="Backtest 2: ages 45 to 65, vs VTTVX")
        official = next((k for k, v in S.OFFICIAL_CASES.items() if v == age), None) if cost == S.COST_BPS else None
        if official:
            st.badge(f"Prospectus {official}", icon=":material/check_circle:", color="blue")
        else:
            st.badge("Custom scenario", icon=":material/tune:", color="gray")

if not case["full_sample"]:
    st.info(f"{tdf} does not cover the full period, so every series uses the common sample "
            f"{case['sample_start']:%b %Y} to {case['sample_end']:%b %Y}.")

# ============================================================================ results at a glance
m = case["metrics"]
p, b, mk = m["Portfolio"], m[tdf], m["S&P 500 TR"]
NAMES = {"p": "Lifecycle portfolio", "b": f"{tdf} (benchmark fund)", "m": "S&P 500 TR (US stocks)"}
n_months = int(p["Months"])

st.html('<div class="section-label">Results</div>')

KPIS = [
    ("Final value of USD 10,000", "USD 10,000 became",
     "Value on 31 October 2026 of a single USD 10,000 investment made on 30 June 2006, with all dividends "
     "reinvested and after trading costs.",
     lambda v: f"{v:,.0f}", lambda d: (f"USD {abs(d):,.0f} more", f"USD {abs(d):,.0f} less"), True, 0.5),
    ("CAGR", "Growth per year",
     "CAGR (compound annual growth rate): the constant yearly return that would turn the starting value into the final "
     "value. The most direct measure of long-run growth.",
     lambda v: pct(v, 2), lambda d: (f"{100 * abs(d):.2f} pp higher", f"{100 * abs(d):.2f} pp lower"), True, 5e-5),
    ("Annualized volatility", "Volatility",
     "Annualized volatility: how much returns typically swing around their average in a year (standard deviation of monthly returns "
     "× √12). Lower means a smoother ride.",
     lambda v: pct(v, 1), lambda d: (f"{100 * abs(d):.1f} pp higher", f"{100 * abs(d):.1f} pp lower"), False, 5e-4),
    ("Max drawdown", "Worst fall",
     "Maximum drawdown: the largest loss from a previous peak to a later low, on month-end values. Shows how much an investor "
     "could have lost on paper in the worst period (here, the 2007-2009 financial crisis).",
     lambda v: pct(v, 1), lambda d: (f"{100 * abs(d):.1f} pp milder", f"{100 * abs(d):.1f} pp deeper"), True, 5e-4),
    ("Sharpe ratio", "Sharpe ratio",
     "Return above 3-month US Treasury bills per unit of volatility (annualized). Higher means more reward for "
     "each unit of risk taken.",
     lambda v: num(v, 2), lambda d: (f"{abs(d):.2f} higher", f"{abs(d):.2f} lower"), True, 5e-3),
]
cols = st.columns(len(KPIS))
for c, (key, label, helptext, fmt, words, good_up, eps) in zip(cols, KPIS):
    with c:
        with st.container(border=True):
            st.markdown(f"**{label}**", help=helptext)
            up_txt, down_txt = words(p[key] - b[key])
            chip = compare_chip(p[key] - b[key], good_up, up_txt, down_txt, eps)
            st.html(f'<div class="kpi-v">{fmt(p[key])}</div>{chip}')
st.html(
    f'<div class="kpi-legend">Figures are for the lifecycle portfolio, 30 June 2006 to '
    f'{case["sample_end"]:%-d %B %Y}. The tag under each figure is the difference from the benchmark fund '
    f'<b>{tdf}</b> ({S.TDF_NAMES[tdf]}). pp = percentage points.</div>')

fv_diff = p["Final value of USD 10,000"] - b["Final value of USD 10,000"]
vol_diff = p["Annualized volatility"] - b["Annualized volatility"]
if abs(vol_diff) < 0.001:
    vol_words = "about as volatile as the fund"
elif vol_diff < 0:
    vol_words = ("slightly less volatile than the fund" if vol_diff > -0.01 else "less volatile than the fund")
else:
    vol_words = ("slightly more volatile than the fund" if vol_diff < 0.01 else "more volatile than the fund")
summary = (
    f"USD 10,000 invested on {pd.Timestamp(S.INVESTMENT_DATE):%-d %B %Y} would have grown to "
    f"<b>{usd(p['Final value of USD 10,000'])}</b> by {case['sample_end']:%-d %B %Y} "
    f"({months_label(n_months)}), a compound growth of <b>{pct(p['CAGR'], 2)} a year</b> after trading costs. "
    f"The benchmark fund {tdf} reached <b>{usd(b['Final value of USD 10,000'])}</b> ({pct(b['CAGR'], 2)} a year), "
    f"so the portfolio ended <b>{usd(abs(fv_diff))} {'below' if fv_diff < 0 else 'above'}</b> it. "
    f"The portfolio was {vol_words} ({pct(p['Annualized volatility'])} vs {pct(b['Annualized volatility'])} "
    f"volatility), and its worst fall was {pct(p['Max drawdown'])} against {pct(b['Max drawdown'])}. "
    f"For reference, a 100% US stock investment (S&P 500) reached {usd(mk['Final value of USD 10,000'])}, "
    f"with {'larger' if mk['Annualized volatility'] > p['Annualized volatility'] else 'smaller'} swings "
    f"({pct(mk['Annualized volatility'])} volatility).")
st.html(f'<div class="summary">{summary}</div>')

# ============================================================================ tabs
t_perf, t_alloc, t_risk, t_metrics, t_method = st.tabs([
    ":material/show_chart: Performance", ":material/pie_chart: How it invests", ":material/shield: Risk",
    ":material/table_chart: All metrics", ":material/menu_book: Method & data"])

# ---------------------------------------------------------------- performance
with t_perf:
    st.subheader("How the investment grew")
    o1, o2 = st.columns([1, 1])
    with o1:
        view = st.segmented_control("Show as", ["USD 10,000 invested", "Growth of USD 1"],
                                    default="USD 10,000 invested", key="perf_view",
                                    help="Same data, two scales. The prospectus uses growth of USD 1 "
                                         "(both series start at 1).")
    with o2:
        show_mkt = st.toggle("Show the S&P 500 for reference", value=True, key="show_mkt",
                             help="100% US stocks. Not the benchmark for this investor, but a useful yardstick "
                                  "for the stock market as a whole.")
    usd_view = view != "Growth of USD 1"
    scale = START_USD if usd_view else 1.0
    w = case["wealth"].rename(columns={"Portfolio": "p", tdf: "b", "S&P 500 TR": "m"}) * scale
    if not show_mkt:
        w = w.drop(columns="m")
    fmt_v = ",.0f" if usd_view else ".2f"
    chart = series_lines(w, NAMES, "Value (USD)" if usd_view else "Value of USD 1 (start = 1)", fmt_v,
                         end_labels=(lambda v: f"{v:,.0f}") if usd_view else (lambda v: f"{v:.2f}"),
                         baseline=scale)
    st.altair_chart(chart, width="stretch")
    st.caption(f"Monthly values from 30 June 2006 to {case['sample_end']:%-d %B %Y}. Dotted line = amount invested. "
               "Portfolio after trading costs; the fund and the index are after their own fees. "
               "Source: Yahoo Finance (adjusted closes, dividends reinvested).")

    st.subheader("Year by year")
    yr, counts = S.calendar_year_returns(case["returns"])
    yr = yr.rename(columns={"Portfolio": "p", tdf: "b", "S&P 500 TR": "m"})
    keys = ["p", "b"] + (["m"] if show_mkt else [])
    ylong = yr[keys].reset_index(names="year").melt("year", var_name="key", value_name="ret")
    ylong["Year"] = ylong["year"].map(lambda y: f"{y}*" if counts.loc[y] < 12 else str(y))
    ylong["Series"] = ylong["key"].map(NAMES)
    dom = [NAMES[k] for k in keys]
    rng = [{"p": C["port"], "b": C["bench"], "m": C["mkt"]}[k] for k in keys]
    year_order = list(dict.fromkeys(ylong["Year"]))
    bars = alt.Chart(ylong).mark_bar(cornerRadiusEnd=2, stroke=None).encode(
        x=alt.X("Year:N", sort=year_order, title=None, axis=alt.Axis(labelAngle=-45 if len(year_order) > 12 else 0)),
        xOffset=alt.XOffset("Series:N", sort=dom),
        y=alt.Y("ret:Q", title="Return in the calendar year", axis=alt.Axis(format="%")),
        color=alt.Color("Series:N", scale=alt.Scale(domain=dom, range=rng),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("Year:N"), alt.Tooltip("Series:N"), alt.Tooltip("ret:Q", title="Return", format=".1%")])
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#888888").encode(y="y:Q")
    st.altair_chart(alt.layer(bars, zero).properties(height=300, usermeta=PNG_ONLY), width="stretch")
    st.caption("\\* Partial years: 2006 covers July to December, 2026 covers January to October.")

# ---------------------------------------------------------------- allocation
with t_alloc:
    st.subheader("Three building blocks")
    st.caption(f"How the portfolio is split today, at age {end_age} (target set at the June 2026 rebalancing). "
               "Percentages next to each ETF are its share of the whole portfolio.")
    st.markdown(building_blocks_html(end_age, g1), unsafe_allow_html=True)   # st.html strips SVG
    _, now_target = S.current_allocation(age, case["sample_end"])
    drift_pp = 100 * (case["weights"].iloc[-1] - now_target).abs().max()
    st.caption(f"Between rebalancings the weights drift with the markets: at the start of "
               f"{case['sample_end']:%B %Y}, no ETF was more than {drift_pp:.1f} percentage points away from its "
               "target. The next rebalancing, in June, brings them back.")

    st.subheader("The glide path: safer with age")
    rows = []
    for a, gs in S.GLIDE_PATH.items():
        wts = S.weights_from_growth_share(gs)
        walked = age <= a <= end_age
        for blk, val in [("Growth", wts[list(S.GROWTH_WEIGHTS)].sum()),
                         ("Defensive", wts[list(S.DEFENSIVE_WEIGHTS)].sum()), ("Gold", wts[S.GOLD_TICKER])]:
            rows.append({"Age": a, "Block": blk, "Weight": val, "In this scenario": "Yes" if walked else "No"})
    gl = pd.DataFrame(rows)
    gl["order"] = gl["Block"].map({"Growth": 0, "Defensive": 1, "Gold": 2})
    blk_dom = ["Growth", "Defensive", "Gold"]
    blk_rng = [C["growth"], C["def"], C["gold"]]
    gbase = alt.Chart(gl).encode(x=alt.X("Age:O", title="Investor's age (each target holds for five years)",
                                         axis=alt.Axis(labelAngle=0)))
    gbars = gbase.mark_bar(width={"band": 0.78}).encode(
        y=alt.Y("Weight:Q", stack="zero", title="Share of the total portfolio", axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("Block:N", scale=alt.Scale(domain=blk_dom, range=blk_rng),
                        legend=alt.Legend(orient="top", title=None)),
        order=alt.Order("order:Q"),
        opacity=alt.condition(alt.datum["In this scenario"] == "Yes", alt.value(1.0), alt.value(0.3)),
        tooltip=[alt.Tooltip("Age:O"), alt.Tooltip("Block:N"), alt.Tooltip("Weight:Q", format=".1%"),
                 alt.Tooltip("In this scenario:N")])
    glabels = gbase.transform_filter(alt.datum.Block == "Growth").mark_text(
        baseline="middle", color="white", fontSize=11, fontWeight=600).encode(
        y=alt.Y("mid:Q"), text=alt.Text("Weight:Q", format=".0%"),
        opacity=alt.condition(alt.datum["In this scenario"] == "Yes", alt.value(1.0), alt.value(0.6))
    ).transform_calculate(mid="datum.Weight / 2")
    st.altair_chart(alt.layer(gbars, glabels).properties(height=300, usermeta=PNG_ONLY), width="stretch")
    step_years = [(a, 2006 + (a - age)) for a in S.GLIDE_PATH if age < a <= end_age]
    st.caption(f"Bold bars: the ages covered in this scenario ({age} to {end_age}).")

    st.subheader("Rebalancing and trading costs")
    eng = case["engine"]
    reb = eng.loc[eng["turnover"] > 0, ["turnover", "cost"]].copy()
    k1, k2, k3 = st.columns(3)
    k1.metric("Rebalancings", f"{len(reb)}", help="One per year, at the end of June (the last one in June 2026).",
              border=True)
    k2.metric("Average share of portfolio traded", pct(case["avg_turnover"], 2),
              help="One-way turnover = ½ × Σ |target weight − weight before trading|, averaged over all rebalancings.",
              border=True)
    k3.metric("Total trading costs", pct(case["total_cost"], 3),
              help=f"Sum of all trading costs as a share of the initial investment, i.e. about "
                   f"{usd(START_USD * case['total_cost'])} per USD 10,000 at {cost:.0f} bps.", border=True)
    tv = reb.copy()
    tv["Year"] = tv.index.year.astype(str)
    step_set = {y for _, y in step_years}
    tv["Step"] = ["Glide-path step" if d.year in step_set else "Routine rebalancing" for d in tv.index]
    tv = tv.reset_index(drop=True)
    tchart = alt.Chart(tv).mark_bar(cornerRadiusEnd=2, color=C["port"]).encode(
        x=alt.X("Year:N", title="June rebalancing", axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("turnover:Q", title="Traded", axis=alt.Axis(format=".0%")),
        opacity=alt.condition(alt.datum.Step == "Glide-path step", alt.value(1.0), alt.value(0.45)),
        tooltip=[alt.Tooltip("Year:N", title="June"), alt.Tooltip("turnover:Q", title="Traded", format=".2%"),
                 alt.Tooltip("cost:Q", title="Cost (share of initial value)", format=".4%"), "Step:N"])
    st.altair_chart(tchart.properties(height=220, usermeta=PNG_ONLY), width="stretch")
    st.caption("Darker bars: years when the portfolio became more prudent (a step of the glide path), so more had "
               "to be traded. Lighter bars: routine yearly rebalancing, which only brings the weights back to target "
               "after a year of market moves.")

# ---------------------------------------------------------------- risk
with t_risk:
    st.subheader("Falls from previous peaks (drawdowns)")
    st.caption("How far each investment was below its previous high, month by month. 0% means at a new high. "
               "Shaded areas mark three market crises.")
    first_year, last_year = case["wealth"].index[0].year, case["wealth"].index[-1].year
    z1, z2 = st.columns([1.4, 1], gap="large")
    with z1:
        yr_from, yr_to = st.slider("Years shown", first_year, last_year, value=(first_year, last_year),
                                   key="dd_years", help="Narrow the period to see a crisis or a single year in detail. "
                                                        "The vertical axis adapts to the period shown.")
    with z2:
        dd_keys = st.pills("Lines shown", ["p", "b", "m"], selection_mode="multi", default=["p", "b", "m"],
                           format_func=lambda k: {"p": "Portfolio", "b": tdf, "m": "S&P 500"}[k], key="dd_lines",
                           help="Hide a line to compare the others more closely.")
    dd = S.drawdown(case["wealth"]).rename(columns={"Portfolio": "p", tdf: "b", "S&P 500 TR": "m"})
    dd = dd.loc[(dd.index.year >= yr_from) & (dd.index.year <= yr_to), [k for k in "pbm" if k in (dd_keys or [])]]
    if dd.shape[1] == 0:
        st.info("Select at least one line to show the chart.", icon=":material/info:")
    else:
        lo, hi = dd.index[0], dd.index[-1]
        bands = pd.DataFrame([{"label": lbl.split(" (")[0],
                               "start": max(pd.Timestamp(s) - pd.offsets.MonthEnd(1), lo),
                               "end": min(pd.Timestamp(e), hi)} for lbl, (s, e) in S.CRISIS_WINDOWS.items()])
        bands = bands[bands["start"] < bands["end"]]
        st.altair_chart(series_lines(dd, NAMES, "Below previous peak", ".0%", baseline=0.0,
                                     bands=(bands, float(dd.min().min()) * 1.04) if len(bands) else None,
                                     height=360, zoom=True), width="stretch")
        st.caption("Tip: hold Shift and scroll on the chart to zoom in, drag to move around, double-click to reset. "
                   "Hover for the exact values of each month.")

    st.subheader("Returns during market crises")
    crisis_rows = []
    for lbl, (s, e) in S.CRISIS_WINDOWS.items():
        row = {"Crisis": lbl}
        for key, colname in [("p", "Portfolio"), ("b", tdf), ("m", "S&P 500 TR")]:
            row[NAMES[key]] = S.window_stats(case["returns"][colname], s, e)["Cumulative return"]
        crisis_rows.append(row)
    cdf = pd.DataFrame(crisis_rows)
    st.dataframe(cdf, hide_index=True, width="stretch",
                 column_config={NAMES[k]: st.column_config.NumberColumn(format="percent") for k in "pbm"})
    st.caption("Cumulative return over fixed calendar windows chosen before looking at results "
               "(same windows as the prospectus robustness appendix). Ages and allocations differ by scenario, "
               "so the portfolio's crisis losses depend on how far along the glide path the investor was.")

    st.subheader("Sensitivity to the US stock market (rolling beta)")
    st.caption("Beta over the previous 36 months. 1.0 = moves like the S&P 500; 0.5 = about half as much. "
               "It falls over time as the glide path shifts money from stocks to bonds. The first value appears "
               "after three years of data.")
    rb = case["rolling_beta"].rename(columns={"Portfolio": "p", tdf: "b"}).dropna(how="all")
    st.altair_chart(series_lines(rb, NAMES, "Beta vs S&P 500 TR", ".2f", baseline=1.0, height=300),
                    width="stretch")

# ---------------------------------------------------------------- all metrics
METRIC_GROUPS = [
    ("Growth", [
        ("Final value of USD 10,000", "Final value of USD 10,000", "usd", "Value at the end of the sample of "
         "USD 10,000 invested on 30 June 2006."),
        ("CAGR", "Growth per year (CAGR)", "pct", "Compound annual growth rate: the constant yearly return that "
         "turns the starting value into the final value."),
        ("Annualized average return", "Average annual return", "pct", "Average monthly return × 12 (arithmetic "
         "mean). It is above the CAGR because returns vary from month to month."),
    ]),
    ("Risk", [
        ("Annualized volatility", "Volatility (annualized)", "pct", "Standard deviation of monthly returns × √12: "
         "the typical size of yearly swings. Lower = smoother."),
        ("Max drawdown", "Worst fall (max drawdown)", "pct", "Largest fall from a previous peak, on month-end "
         "values."),
        ("Beta vs S&P 500 TR", "Beta vs S&P 500", "num", "Sensitivity to the US stock market from a regression of "
         "monthly excess returns. Not annualized. 1 = moves like the S&P 500."),
    ]),
    ("Risk-adjusted return", [
        ("Sharpe ratio", "Sharpe ratio", "num", "Average return above T-bills divided by its volatility, "
         "annualized (× √12). Higher = more reward per unit of risk."),
        ("Alpha vs S&P 500 TR (ann.)", "Alpha vs S&P 500 (per year)", "pct", "Return not explained by exposure "
         "to the S&P 500 (CAPM regression intercept × 12). Here it mostly reflects the mix of international "
         "stocks, bonds and gold, not stock-picking skill."),
        ("t-stat alpha vs S&P 500 TR", "t-statistic of that alpha", "num", "Reliability of the alpha estimate. "
         "Roughly, |t| below 2 means the alpha is not statistically different from zero (5% level)."),
    ]),
    ("Compared with the target-date fund", [
        ("Alpha vs target-date fund (ann.)", "Alpha vs fund (per year)", "pct", "Return not explained by "
         "exposure to the benchmark fund (regression on the fund's excess returns, intercept × 12)."),
        ("t-stat alpha vs target-date fund", "t-statistic of that alpha", "num", "|t| below about 2: not "
         "statistically different from zero."),
        ("Beta vs target-date fund", "Beta vs fund", "num", "Sensitivity to the benchmark fund's returns. "
         "1 = moves one-for-one with the fund."),
        ("Tracking error vs target-date fund", "Tracking error vs fund", "pct", "Volatility of the monthly "
         "return difference vs the fund × √12: how closely the portfolio follows it."),
        ("Information ratio vs target-date fund", "Information ratio vs fund", "num", "Average return difference "
         "vs the fund divided by the tracking error, annualized. Positive = beat the fund on average."),
        ("t-stat active return vs target-date fund", "t-statistic of that information ratio", "num",
         "Whether the average return difference vs the fund is statistically different from zero "
         "(= information ratio × √years). Roughly, |t| below 2: it is not."),
    ]),
    ("Sample", [
        ("Months", "Number of monthly returns", "int", "Observations used for every measure above."),
    ]),
]
assert sorted(r[0] for _, rows_ in METRIC_GROUPS for r in rows_) == sorted(m.index), "metric table incomplete"


def fmt_cell(v, kind):
    if pd.isna(v):
        return "–"
    return {"usd": f"{v:,.0f}", "pct": f"{100 * v:.2f}%", "num": f"{v:.2f}", "int": f"{int(v)}"}[kind]


with t_metrics:
    st.subheader("All performance measures")
    st.caption("Monthly data, July 2006 to October 2026. Annualized where stated; beta is not annualized. "
               "Risk-free rate: 3-month US Treasury bill (FRED TB3MS). Market: S&P 500 Total Return index. "
               "“–” = not applicable (a series compared with itself).")
    head = (f'<tr><th>Measure</th><th>{swatch("port")} Portfolio</th><th>{swatch("bench")} {tdf}</th>'
            f'<th>{swatch("mkt", dashed=True)} S&amp;P 500 TR</th><th>What it tells you</th></tr>')
    body = []
    for grp, rows_ in METRIC_GROUPS:
        body.append(f'<tr class="grp"><td colspan="5">{grp}</td></tr>')
        for key, label, kind, desc in rows_:
            body.append(f'<tr><td>{label}</td><td class="port">{fmt_cell(m.loc[key, "Portfolio"], kind)}</td>'
                        f'<td>{fmt_cell(m.loc[key, tdf], kind)}</td><td>{fmt_cell(m.loc[key, "S&P 500 TR"], kind)}'
                        f'</td><td class="desc">{desc}</td></tr>')
    st.html(f'<div class="tbl-wrap"><table class="mt"><thead>{head}</thead><tbody>{"".join(body)}</tbody>'
            f'</table></div>')
    d1, d2, _ = st.columns([1, 1.2, 1.3])
    d1.download_button("Download measures (CSV)", m.to_csv().encode(), file_name=f"metrics_age{age}_{cost:.0f}bps.csv",
                       mime="text/csv", icon=":material/download:", width="stretch")
    monthly = case["returns"].join(case["rf"].rename("Risk-free (monthly)"))
    d2.download_button("Download monthly returns (CSV)", monthly.to_csv().encode(),
                       file_name=f"monthly_returns_age{age}_{cost:.0f}bps.csv", mime="text/csv",
                       icon=":material/download:", width="stretch")

# ---------------------------------------------------------------- method
with t_method:
    gp_row = "".join(f"<td>{a}</td>" for a in S.GLIDE_PATH)
    gp_val = "".join(f"<td>{v:.0%}</td>" for v in S.GLIDE_PATH.values())
    tdf_chips = "".join(f'<span class="mchip">{a} → {t}</span>' for a, t in S.TDF_BY_START_AGE.items())
    st.subheader("How the backtest works")
    st.html(f"""
<div class="mgrid">
  <div class="mcard"><div class="mtitle">Data</div><ul>
    <li><b>Prices:</b> monthly adjusted closes (dividends reinvested) from Yahoo Finance via <code>yfinance</code>.</li>
    <li><b>Risk-free rate:</b> FRED series TB3MS; monthly rate = TB3MS / 100 / 12.</li>
    <li><b>Sample:</b> July 2006 to October 2026, 244 monthly returns.</li>
    <li><b>Returns:</b> simple returns between consecutive month-end closes.</li></ul></div>
  <div class="mcard"><div class="mtitle">Allocation rule</div><ul>
    <li><b>Growth block:</b> VTI 55%, EFA 31%, EEM 10%, VNQ 4%.</li>
    <li><b>Defensive block:</b> AGG 75%, TIP 25%.</li>
    <li><b>Gold:</b> GLD fixed at 5%.</li></ul>
    <div class="msub">Growth share of the 95% outside gold, by age</div>
    <table class="mgp"><tr class="mgp-age">{gp_row}</tr><tr>{gp_val}</tr></table>
    <div class="mnote">The target depends only on age and the calendar (no market data, so no look-ahead).</div></div>
  <div class="mcard"><div class="mtitle">Implementation</div><ul>
    <li>Rebalanced to target at every <b>end of June</b>; weights drift with returns in between.</li>
    <li><b>Trading cost</b> = cost rate × one-way turnover, with one-way turnover = ½ × Σ |target − pre-trade
        weight|, deducted from the portfolio at the end of June.</li>
    <li>No cost on the initial purchase. Benchmarks pay no trading costs (fund expenses are already in their
        prices).</li>
    <li>Single initial investment held in an IRA, so no taxes on rebalancing.</li></ul></div>
  <div class="mcard"><div class="mtitle">Benchmarks</div><ul>
    <li><b>Target-date fund:</b> the Vanguard fund for someone retiring at 65, by age in July 2006:</li></ul>
    <div class="mchips">{tdf_chips}</div><ul>
    <li><b>Market:</b> the S&amp;P 500 Total Return index, used for alpha and beta.</li></ul></div>
</div>""")

    st.subheader("Limitations")
    limits = [
        ("One historical sample", "20 years of one market path; the future can be very different."),
        ("Single initial investment", "A real IRA receives periodic contributions within annual limits."),
        ("Overlapping scenarios", "All ages use the same market period, so they are not independent tests."),
        ("Hindsight in ETF selection", "The ETFs were chosen today, so funds that closed are not considered "
                                       "(survivorship)."),
        ("Currency", "EFA and EEM carry unhedged foreign-currency risk for a USD investor."),
        ("Costs", "Only trading costs are modelled; ETF fees are already in their prices."),
        ("A benchmark that changed", "Vanguard raised the funds' foreign shares in 2010 and 2015 and added "
                                     "international bonds in 2013; our rule stayed fixed."),
    ]
    st.html('<div class="mgrid lgrid">' + "".join(
        f'<div class="mcard lcard"><div class="mtitle">{t}</div><div class="ltext">{d}</div></div>'
        for t, d in limits) + "</div>")

    if source == "live":
        data_txt = "Live download (Yahoo Finance, FRED), cached for 12 hours."
    else:
        data_txt = (f"Versioned snapshot created {meta['created_utc']} ({meta['first_month']} to "
                    f"{meta['last_month']}). Source: {meta['source']}.")
        if "reason" in meta:
            data_txt += (f"<br><span class=\"mnote\">Reason the live download was not used: "
                         f"{meta['reason']}</span>")
    repo = (f'<a href="{REPO_URL}" target="_blank">{REPO_URL}</a>' if REPO_URL.startswith("http") else REPO_URL)
    st.html(f"""
<div class="mgrid mfoot">
  <div><div class="mtitle">Data in use</div><div class="ltext">{data_txt}</div></div>
  <div><div class="mtitle">About</div><div class="ltext">Course project for <b>2270 Financial Modeling</b>, Nova SBE.
    Moodle group <b>{GROUP}</b>: {", ".join(MEMBERS)}.<br>The calculations are the same Python code as the project
    notebook (<code>strategy.py</code>), so the two prospectus cases reproduce the prospectus numbers exactly.<br>
    Source code and run instructions: {repo}</div></div>
</div>""")

st.html('<div class="foot">Historical simulation for a university course project. Past performance does not '
        'guarantee future results. This is not investment advice.</div>')
