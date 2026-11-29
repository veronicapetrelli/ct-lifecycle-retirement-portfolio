"""Streamlit app: Stepped Lifecycle Retirement Portfolio.

Interface and charts only. Every number comes from strategy.py, the same code
as the Colab notebook, so with default settings (age 25 or 45, 5 bps) the app
reproduces the prospectus figures."""
import os

import altair as alt
import pandas as pd
import streamlit as st

import strategy as S

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT_DIR = os.path.join(APP_DIR, "data")
REPO_URL = "[GITHUB REPOSITORY URL]"
COLORS = {"Portfolio": "#257de0", "TDF": "#f47230", "S&P 500 TR": "#00b894"}
PCT_ROWS = {"Annualized average return", "CAGR", "Annualized volatility", "Alpha vs S&P 500 TR (ann.)",
            "Max drawdown", "Alpha vs target-date fund (ann.)", "Tracking error vs target-date fund"}
OFFICIAL_SERIES = S.ASSETS + [S.TDF_BY_START_AGE[25], S.TDF_BY_START_AGE[45], S.MARKET_TICKER, "RF"]

st.set_page_config(page_title="Stepped Lifecycle Retirement Portfolio", layout="wide")


# ----------------------------------------------------------------------------- data
@st.cache_data(ttl=12 * 3600, show_spinner="Downloading prices (Yahoo Finance) and T-bill rates (FRED)...")
def load_live():
    prices, _ = S.download_prices()
    tb3ms = S.download_risk_free()
    return prices, tb3ms


@st.cache_data(show_spinner=False)
def load_snapshot():
    return S.load_snapshot(SNAPSHOT_DIR)


def load_panel():
    """Live API first; versioned snapshot only if the live call fails or is incomplete."""
    try:
        if os.environ.get("APP_DATA_SOURCE") == "snapshot":     # used by the parity test only
            raise RuntimeError("snapshot requested")
        prices, tb3ms = load_live()
        panel = S.build_return_panel(prices, tb3ms)
        if len(panel) != 244 or panel[OFFICIAL_SERIES].isna().any().any():
            raise ValueError("live data incomplete for the official sample")
        return panel, "live", None
    except Exception as err:  # Yahoo often rate-limits cloud servers
        prices, tb3ms, meta = load_snapshot()
        meta = dict(meta, reason=type(err).__name__)
        return S.build_return_panel(prices, tb3ms), "snapshot", meta


@st.cache_data(show_spinner=False)
def compute(panel, start_age, cost_bps):
    return S.run_case(panel, start_age, cost_bps=cost_bps)


def fmt_metrics(df):
    out = df.copy().astype(object)
    for r in df.index:
        for c in df.columns:
            v = df.loc[r, c]
            if pd.isna(v):
                out.loc[r, c] = "n/a"
            elif r in PCT_ROWS:
                out.loc[r, c] = f"{100 * v:.2f}%"
            elif r == "Final value of USD 10,000":
                out.loc[r, c] = f"{v:,.0f}"
            elif r == "Months":
                out.loc[r, c] = f"{int(v)}"
            else:
                out.loc[r, c] = f"{v:.2f}"
    return out


def line_chart(df, y_title, y_format, tdf, dashed=("S&P 500 TR",), zero=None):
    long = df.reset_index().melt(id_vars=df.index.name or "index", var_name="Series", value_name="value")
    long = long.rename(columns={df.index.name or "index": "Date"}).dropna()
    domain = [c for c in ["Portfolio", tdf, "S&P 500 TR"] if c in df.columns]
    rng = [COLORS["Portfolio"] if c == "Portfolio" else COLORS["S&P 500 TR"] if c == "S&P 500 TR" else COLORS["TDF"]
           for c in domain]
    hover = alt.selection_point(fields=["Date"], nearest=True, on="pointerover", empty=False)
    base = alt.Chart(long).encode(
        x=alt.X("Date:T", title=None),
        y=alt.Y("value:Q", title=y_title, axis=alt.Axis(format=y_format)),
        color=alt.Color("Series:N", scale=alt.Scale(domain=domain, range=rng), legend=alt.Legend(orient="top", title=None)),
        strokeDash=alt.condition(alt.FieldOneOfPredicate("Series", list(dashed)), alt.value([5, 3]), alt.value([1, 0])))
    lines = base.mark_line(strokeWidth=2)
    points = base.mark_point(size=40, filled=True).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("Date:T", format="%b %Y"), "Series:N", alt.Tooltip("value:Q", format=y_format)]
    ).add_params(hover)
    rule = alt.Chart(long).mark_rule(color="#999999").encode(x="Date:T").transform_filter(hover)
    layers = [lines, points, rule]
    if zero is not None:
        layers.append(alt.Chart(pd.DataFrame({"y": [zero]})).mark_rule(color="#bbbbbb").encode(y="y:Q"))
    return alt.layer(*layers).properties(height=340)


# ----------------------------------------------------------------------------- controls
if "age" not in st.session_state:
    st.session_state.age = 25
    st.session_state.cost = 5


def set_official(age):
    st.session_state.age = age
    st.session_state.cost = 5


with st.sidebar:
    st.header("Assumptions")
    st.slider("Investor age in July 2006", 25, 45, step=5, key="age",
              help="Each age walks a different 20-year stretch of the same glide path over Jul 2006-Oct 2026.")
    st.slider("Transaction cost (bps of one-way turnover)", 0, 20, step=1, key="cost",
              help="Charged at each annual rebalancing (end of June). Default 5 bps.")
    st.caption("Restore the two official cases of the prospectus:")
    c1, c2 = st.columns(2)
    c1.button("Backtest 1 (25)", on_click=set_official, args=(25,), width="stretch")
    c2.button("Backtest 2 (45)", on_click=set_official, args=(45,), width="stretch")
    st.divider()
    st.caption("Benchmark mapping (Vanguard target-date fund closest to retirement at 65): "
               + ", ".join(f"{a} → {t}" for a, t in S.TDF_BY_START_AGE.items()))

age, cost = int(st.session_state.age), float(st.session_state.cost)
panel, source, meta = load_panel()
case = compute(panel, age, cost)
tdf = case["tdf"]
official = age in S.OFFICIAL_CASES.values() and cost == S.COST_BPS

# ----------------------------------------------------------------------------- header
st.title("Stepped Lifecycle Retirement Portfolio")
st.markdown(
    f"A US retail investor saving for retirement in an IRA. Gold is fixed at 5%; the other 95% moves from growth "
    f"ETFs to defensive ETFs in five-year steps. This view: investor aged **{age}** in July 2006 and **{case['end_age']}** "
    f"in October 2026, against **{tdf}** ({S.TDF_NAMES[tdf]}) and the S&P 500 Total Return index. "
    f"{'Official prospectus case.' if official else 'Custom assumptions.'}")
if source == "snapshot":
    st.warning(f"Live data could not be loaded, so the app is using the versioned data snapshot created "
               f"{meta['created_utc']} ({meta['first_month']} to {meta['last_month']}). Error type: {meta['reason']}.")
if not case["full_sample"]:
    st.info(f"{tdf} does not cover the full period, so every series uses the common sample "
            f"{case['sample_start']:%b %Y} to {case['sample_end']:%b %Y}.")

m = case["metrics"]
p, b = m["Portfolio"], m[tdf]
k1, k2, k3, k4 = st.columns(4)
k1.metric("USD 10,000 became", f"{p['Final value of USD 10,000']:,.0f}",
          f"{p['Final value of USD 10,000'] - b['Final value of USD 10,000']:+,.0f} vs {tdf}")
k2.metric("CAGR", f"{p['CAGR']:.2%}", f"{100 * (p['CAGR'] - b['CAGR']):+.2f} pp vs {tdf}")
k3.metric("Annualized volatility", f"{p['Annualized volatility']:.2%}",
          f"{100 * (p['Annualized volatility'] - b['Annualized volatility']):+.2f} pp vs {tdf}", delta_color="inverse")
k4.metric("Max drawdown", f"{p['Max drawdown']:.1%}",
          f"{100 * (p['Max drawdown'] - b['Max drawdown']):+.1f} pp vs {tdf}")

tab_perf, tab_alloc, tab_risk, tab_method = st.tabs(["Performance", "Allocation", "Risk", "Method"])

with tab_perf:
    st.subheader(f"Growth of USD 1 invested on 30 June 2006 ({case['sample_start']:%b %Y}-{case['sample_end']:%b %Y})")
    w = case["wealth"].copy()
    w.index.name = "Date"
    st.altair_chart(line_chart(w, "Value of USD 1 (start = 1)", ".2f", tdf, zero=1.0), width="stretch")
    st.caption("Portfolio net of transaction costs; fund and index returns already net of their own expenses. "
               "Source: Yahoo Finance (adjusted closes), FRED TB3MS.")
    st.subheader("Performance measures (monthly data, annualized where stated; beta not annualized)")
    st.dataframe(fmt_metrics(m), width="stretch")

with tab_alloc:
    now_age, now_w = S.current_allocation(age, case["sample_end"])
    st.subheader(f"Target portfolio today (age {now_age}, from July 2026)")
    alloc = pd.DataFrame({"Target weight": now_w,
                          "Drifted weight, start of Oct 2026": case["weights"].iloc[-1]})
    alloc["Sleeve"] = ["Growth"] * 4 + ["Defensive"] * 2 + ["Gold"]
    st.dataframe(alloc[["Sleeve", "Target weight", "Drifted weight, start of Oct 2026"]].style.format(
        {"Target weight": "{:.1%}", "Drifted weight, start of Oct 2026": "{:.1%}"}), width="stretch")
    st.subheader("Glide path followed in this backtest (growth share of the 95% outside gold)")
    g = (case["targets"][list(S.GROWTH_WEIGHTS)].sum(axis=1) / (1 - S.GOLD_WEIGHT)).rename("Growth share")
    gdf = g.reset_index().rename(columns={"month": "Date"})
    st.altair_chart(alt.Chart(gdf).mark_line(interpolate="step-after", color=COLORS["Portfolio"], strokeWidth=2).encode(
        x=alt.X("Date:T", title=None), y=alt.Y("Growth share:Q", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
        tooltip=[alt.Tooltip("Date:T", format="%b %Y"), alt.Tooltip("Growth share:Q", format=".0%")]).properties(height=220),
        width="stretch")
    st.caption(f"Average one-way turnover per rebalancing: {case['avg_turnover']:.2%}. "
               f"Total transaction costs over the period: {case['total_cost']:.3%} of the initial investment.")

with tab_risk:
    st.subheader("36-month rolling beta vs S&P 500 TR (excess returns)")
    rb = case["rolling_beta"].copy()
    rb.index.name = "Date"
    st.altair_chart(line_chart(rb, "Beta", ".2f", tdf), width="stretch")
    st.subheader("Drawdown: fall from the previous peak")
    dd = S.drawdown(case["wealth"])
    dd.index.name = "Date"
    st.altair_chart(line_chart(dd, "Drawdown", ".0%", tdf, zero=0.0), width="stretch")

with tab_method:
    st.markdown(f"""
**Data.** Monthly adjusted closes (dividends reinvested) from Yahoo Finance via `yfinance`; risk-free rate from FRED
series TB3MS (monthly rate = TB3MS/100/12). Sample July 2006 to October 2026 (244 months).

**Rule.** Growth sleeve VTI 55%, EFA 31%, EEM 10%, VNQ 4%; defensive sleeve AGG 75%, TIP 25%; GLD fixed at 5%.
Growth share of the 95% by age: 25: 95%, 30: 90%, 35: 85%, 40: 75%, 45: 65%, 50: 55%, 55: 45%, 60: 35%, 65: 30%.
The target depends only on age and the calendar (no market data, no look-ahead).

**Implementation.** Rebalanced to target every end of June; weights drift with returns in between. Cost =
cost rate x one-way turnover, with one-way turnover = 0.5 x sum(|target - pre-trade weight|). No cost on the initial
purchase. Benchmarks pay no trading costs (fund expenses are already in their prices).

**Measures.** Annualized average return = 12 x mean; CAGR; volatility = sqrt(12) x std; Sharpe = sqrt(12) x
mean(Rp - Rf)/std(Rp - Rf); alpha and beta from OLS of excess returns on S&P 500 TR excess returns (alpha x 12, beta
not annualized); alpha vs the target-date fund from the same regression on the fund; information ratio =
sqrt(12) x mean(Rp - Rb)/std(Rp - Rb) vs the fund.

**Limits.** Historical simulation on one 20-year sample; single initial investment (a real IRA receives periodic
contributions within annual limits); unhedged currency exposure in EFA and EEM; ETF universe chosen today. This is
a course project (2270 Financial Modeling, Nova SBE, Moodle group CT), not investment advice.

Source code and run instructions: {REPO_URL}
""")
    st.caption(f"Data source in use: {'live API' if source == 'live' else 'versioned snapshot'}.")
