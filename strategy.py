"""Stepped Lifecycle Retirement Portfolio.

Pure functions for data, target weights, the backtest engine and performance
metrics. The Streamlit app imports this module; the Colab notebook contains a
synchronized copy of the same code (sections are delimited by `# %%` markers).
"""

# %% [config]
import io
import json
import time
import urllib.request

import numpy as np
import pandas as pd

# Sample. yfinance `end` is exclusive, so end='2026-11-01' keeps October 2026.
# The June 2006 month-end price is needed for the July 2006 return.
START_DOWNLOAD = "2006-06-01"
END_DOWNLOAD = "2026-11-01"
INVESTMENT_DATE = "2006-06-30"     # initial investment; wealth index = 1 here
FIRST_RETURN_MONTH = "2006-07-31"
LAST_RETURN_MONTH = "2026-10-31"

# Portfolio universe (frozen group decision 3).
GROWTH_WEIGHTS = {"VTI": 0.55, "EFA": 0.31, "EEM": 0.10, "VNQ": 0.04}
DEFENSIVE_WEIGHTS = {"AGG": 0.75, "TIP": 0.25}
GOLD_TICKER = "GLD"
GOLD_WEIGHT = 0.05
ASSETS = list(GROWTH_WEIGHTS) + list(DEFENSIVE_WEIGHTS) + [GOLD_TICKER]

# Glide path: growth share of the 95% outside gold, by age (frozen decision 2).
GLIDE_PATH = {25: 0.95, 30: 0.90, 35: 0.85, 40: 0.75, 45: 0.65,
              50: 0.55, 55: 0.45, 60: 0.35, 65: 0.30}
MIN_AGE, MAX_AGE = 25, 65
REBALANCE_MONTH = 6                # end of June; new target applies from July

# Benchmarks (frozen decision 4) and the app mapping by start age in 2006.
MARKET_TICKER = "^SP500TR"
TDF_BY_START_AGE = {25: "VTIVX", 30: "VFORX", 35: "VTTHX", 40: "VTHRX", 45: "VTTVX"}
TDF_NAMES = {"VTIVX": "Vanguard Target Retirement 2045",
             "VFORX": "Vanguard Target Retirement 2040",
             "VTTHX": "Vanguard Target Retirement 2035",
             "VTHRX": "Vanguard Target Retirement 2030",
             "VTTVX": "Vanguard Target Retirement 2025"}
OFFICIAL_CASES = {"Backtest 1": 25, "Backtest 2": 45}
ALL_TICKERS = ASSETS + list(TDF_BY_START_AGE.values()) + [MARKET_TICKER]

# Costs and conventions (frozen decisions 6-7).
COST_BPS = 5.0                     # bps of one-way turnover at each rebalancing
ROLLING_WINDOW = 36                # months, rolling beta
INITIAL_INVESTMENT_USD = 10_000    # illustrative only
RF_SERIES = "TB3MS"
RF_URL = ("https://fred.stlouisfed.org/graph/fredgraph.csv?id=TB3MS"
          "&cosd=2006-06-01&coed=2026-10-01")

# Crisis windows for the robustness appendix (fixed calendar windows).
CRISIS_WINDOWS = {"GFC (Nov 2007-Feb 2009)": ("2007-11-30", "2009-02-28"),
                  "COVID crash (Feb-Mar 2020)": ("2020-02-29", "2020-03-31"),
                  "2022 rate shock (Jan-Dec 2022)": ("2022-01-31", "2022-12-31")}


# %% [data]
MONTH_END = "ME" if tuple(int(x) for x in pd.__version__.split(".")[:2]) >= (2, 2) else "M"


def to_month_end(index):
    """Relabel any date index to calendar month-end timestamps (tz-naive)."""
    idx = pd.DatetimeIndex(pd.to_datetime(index))
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx.to_period("M").to_timestamp(how="end").normalize()


def download_prices(tickers=ALL_TICKERS, start=START_DOWNLOAD, end=END_DOWNLOAD):
    """Monthly adjusted (total-return proxy) closes from Yahoo Finance.

    Daily closes with auto_adjust=True (splits and distributions reinvested),
    sampled at the last trading day of each calendar month.
    """
    import yfinance as yf
    raw = yf.download(list(tickers), start=start, end=end, interval="1d",
                      auto_adjust=True, progress=False, threads=True)
    close = raw["Close"]
    if isinstance(close, pd.Series):
        close = close.to_frame(list(tickers)[0])
    close.index = pd.DatetimeIndex(close.index)
    if close.index.tz is not None:
        close.index = close.index.tz_localize(None)
    monthly = close.resample(MONTH_END).last()           # last available close per month
    monthly.index = to_month_end(monthly.index)
    missing = [t for t in tickers if t not in monthly.columns]
    if missing:
        raise ValueError(f"Tickers not returned by Yahoo Finance: {missing}")
    return monthly[list(tickers)], close[list(tickers)]


def download_risk_free(url=RF_URL, attempts=3):
    """FRED TB3MS (3-month T-bill, % p.a., monthly average), keyless CSV endpoint."""
    last_err = None
    for i in range(attempts):
        try:
            # default Python user agent: FRED rejects some browser-like agents
            with urllib.request.urlopen(url, timeout=30) as resp:
                text = resp.read().decode()
            tb = pd.read_csv(io.StringIO(text), index_col=0, parse_dates=True)
            tb = pd.to_numeric(tb.iloc[:, 0], errors="coerce")
            tb.index = to_month_end(tb.index)
            tb.name = RF_SERIES
            return tb
        except Exception as err:          # network hiccup: retry with a pause
            last_err = err
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"FRED download failed after {attempts} attempts: {last_err!r}")


def save_snapshot(prices, tb3ms, folder):
    """Versioned data snapshot for the app's fallback (never the notebook's source)."""
    import os
    os.makedirs(folder, exist_ok=True)
    prices.to_csv(os.path.join(folder, "prices_monthly.csv"))
    tb3ms.to_frame().to_csv(os.path.join(folder, "tb3ms.csv"))
    meta = {"created_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"),
            "source": "Yahoo Finance via yfinance (auto_adjust=True); FRED TB3MS",
            "first_month": str(prices.index[0].date()), "last_month": str(prices.index[-1].date())}
    with open(os.path.join(folder, "snapshot_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    return meta


def load_snapshot(folder):
    import os
    prices = pd.read_csv(os.path.join(folder, "prices_monthly.csv"), index_col=0, parse_dates=True)
    tb3ms = pd.read_csv(os.path.join(folder, "tb3ms.csv"), index_col=0, parse_dates=True).iloc[:, 0]
    with open(os.path.join(folder, "snapshot_meta.json")) as f:
        meta = json.load(f)
    return prices, tb3ms, meta


def data_audit(prices, daily_close=None):
    """First/last valid observation and gaps for each ticker."""
    rows = []
    for t in prices.columns:
        s = prices[t]
        first, last = s.first_valid_index(), s.last_valid_index()
        inside = s.loc[first:last] if first is not None else s
        row = {"ticker": t,
               "first month": None if first is None else first.date(),
               "last month": None if last is None else last.date(),
               "months": int(s.notna().sum()),
               "gaps inside range": int(inside.isna().sum())}
        if daily_close is not None:
            d = daily_close[t].dropna()
            row["first daily obs"] = d.index.min().date() if len(d) else None
            row["last daily obs"] = d.index.max().date() if len(d) else None
        rows.append(row)
    return pd.DataFrame(rows).set_index("ticker")


def simple_returns(prices):
    """Simple monthly returns; no forward fill across gaps."""
    return prices.pct_change(fill_method=None)


def build_return_panel(prices, rf_annual_pct,
                       first=FIRST_RETURN_MONTH, last=LAST_RETURN_MONTH):
    """Asset/benchmark simple returns and the monthly risk-free, on one calendar."""
    rets = simple_returns(prices).loc[first:last].copy()
    rf = (rf_annual_pct / 100 / 12).reindex(rets.index)
    rets["RF"] = rf
    return rets


def common_sample(panel, columns):
    """Longest contiguous block of months where all `columns` are available."""
    ok = panel[columns].notna().all(axis=1)
    if not ok.any():
        raise ValueError("No month with complete data for the requested columns.")
    first = ok.idxmax()
    sub = panel.loc[first:, columns]
    bad = sub.notna().all(axis=1) == False   # noqa: E712
    last = sub.index[-1] if not bad.any() else sub.index[bad.argmax() - 1]
    return panel.loc[first:last, columns]


# %% [weights]
def age_in_holding_year(month_end, start_age, first_month=FIRST_RETURN_MONTH):
    """Investor age during the holding year that starts each July.

    Depends only on the calendar and the start age (no market data)."""
    m = pd.Timestamp(month_end)
    f = pd.Timestamp(first_month)
    months_elapsed = (m.year - f.year) * 12 + (m.month - f.month)
    return start_age + months_elapsed // 12


def stepped_growth_share(age):
    """Growth share of the 95% outside gold: constant within each 5-year step."""
    a = int(min(max(age, MIN_AGE), MAX_AGE))
    return GLIDE_PATH[MIN_AGE + 5 * ((a - MIN_AGE) // 5)]


def make_glide(kind="stepped", start_age=25, end_age=None, constant=None):
    """Return a function age -> growth share.

    kind='stepped' : frozen group path (base case).
    kind='linear'  : straight line between the stepped values at start_age and end_age.
    kind='static'  : constant growth share (constructed benchmark)."""
    if kind == "stepped":
        return stepped_growth_share
    if kind == "linear":
        g0, g1 = stepped_growth_share(start_age), stepped_growth_share(end_age)

        def linear(age):
            a = min(max(age, start_age), end_age)
            return g0 + (g1 - g0) * (a - start_age) / (end_age - start_age)
        return linear
    if kind == "static":
        return lambda age: float(constant)
    raise ValueError(kind)


def weights_from_growth_share(g):
    """Total weights of the 7 ETFs for a growth share g of the 95% outside gold."""
    w = {t: (1 - GOLD_WEIGHT) * g * wi for t, wi in GROWTH_WEIGHTS.items()}
    w.update({t: (1 - GOLD_WEIGHT) * (1 - g) * wi for t, wi in DEFENSIVE_WEIGHTS.items()})
    w[GOLD_TICKER] = GOLD_WEIGHT
    return pd.Series(w)[ASSETS]


def target_schedule(months, start_age, glide=stepped_growth_share):
    """Target weights for each return month (decided at the preceding end of June).

    Inputs are dates and the start age only, so targets cannot use future prices."""
    rows = {}
    for m in months:
        g = glide(age_in_holding_year(m, start_age))
        rows[pd.Timestamp(m)] = weights_from_growth_share(g)
    tw = pd.DataFrame(rows).T
    tw.index.name = "month"
    assert (tw.values >= -1e-12).all(), "negative target weight"
    assert np.allclose(tw.sum(axis=1), 1.0, atol=1e-10), "target weights do not sum to 1"
    return tw


def average_growth_share(months, start_age, glide=stepped_growth_share):
    return float(np.mean([glide(age_in_holding_year(m, start_age)) for m in months]))


# %% [engine]
def run_backtest(asset_returns, targets, cost_bps=COST_BPS,
                 include_initial_cost=False, rebalance_month=REBALANCE_MONTH):
    """Value-based backtest with drift between annual rebalancings.

    asset_returns : DataFrame of simple returns (month-end index, columns = ASSETS)
    targets       : DataFrame of target weights for each return month
    At the end of each rebalancing month (June): pre-trade weights after the
    month's return, target for the next month, one-way turnover
    0.5*sum|target - pretrade|, cost = cost_bps/1e4 * turnover * value,
    reallocation to target. Between rebalancings each position grows with its
    own return (weights drift)."""
    cols = list(targets.columns)
    R = asset_returns[cols].to_numpy(dtype=float)
    T = targets[cols].to_numpy(dtype=float)
    idx = asset_returns.index
    assert idx.equals(targets.index), "returns and targets must share the calendar"
    assert not np.isnan(R).any(), "missing asset returns inside the backtest sample"
    n = len(idx)
    c = cost_bps / 1e4

    value = 1.0
    initial_cost = c * 1.0 if include_initial_cost else 0.0  # buying 100% of the portfolio
    value -= initial_cost
    holdings = T[0] * value                     # dollar value per ETF

    out_ret = np.empty(n)
    out_val = np.empty(n)
    out_turn = np.zeros(n)
    out_cost = np.zeros(n)
    w_start = np.empty((n, len(cols)))
    w_pre = np.full((n, len(cols)), np.nan)
    prev_value = 1.0
    for t in range(n):
        w_start[t] = holdings / holdings.sum()
        holdings = holdings * (1.0 + R[t])
        v_pre = holdings.sum()
        cost = initial_cost if t == 0 else 0.0
        if idx[t].month == rebalance_month and t < n - 1:
            pre = holdings / v_pre
            w_pre[t] = pre
            turnover = 0.5 * np.abs(T[t + 1] - pre).sum()
            trade_cost = c * turnover * v_pre
            v_post = v_pre - trade_cost
            holdings = T[t + 1] * v_post
            out_turn[t] = turnover
            cost += trade_cost
        else:
            v_post = v_pre
        out_ret[t] = v_post / prev_value - 1.0
        out_val[t] = v_post
        out_cost[t] = cost
        prev_value = v_post

    res = pd.DataFrame({"return": out_ret, "value": out_val,
                        "turnover": out_turn, "cost": out_cost}, index=idx)
    weights = pd.DataFrame(w_start, index=idx, columns=cols)
    pretrade = pd.DataFrame(w_pre, index=idx, columns=cols).dropna()
    assert (weights.values >= -1e-12).all(), "negative weight: short position"
    assert np.allclose(weights.sum(axis=1), 1.0, atol=1e-10), "weights do not sum to 1 (leverage/cash)"
    return {"result": res, "weights": weights, "pretrade": pretrade, "targets": targets}


# %% [metrics]
def ols(y, x):
    """OLS of y on a constant and x. Returns coefficients, standard errors, t-stats."""
    y = np.asarray(y, dtype=float)
    X = np.column_stack([np.ones(len(y)), np.asarray(x, dtype=float)])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    n, k = X.shape
    s2 = resid @ resid / (n - k)
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    r2 = 1 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean()))
    return {"alpha": coef[0], "beta": coef[1], "se_alpha": se[0], "se_beta": se[1],
            "t_alpha": coef[0] / se[0], "t_beta": coef[1] / se[1], "r2": r2,
            "resid_std": np.sqrt(s2), "n": n}


def wealth_index(returns, base_date=INVESTMENT_DATE):
    """cumprod(1 + R) with a base row equal to 1 at the investment date."""
    w = (1 + returns).cumprod()
    base = pd.Series(1.0, index=[pd.Timestamp(base_date)])
    if isinstance(returns, pd.DataFrame):
        base = pd.DataFrame(1.0, index=[pd.Timestamp(base_date)], columns=returns.columns)
    return pd.concat([base, w])


def drawdown(wealth):
    return wealth / wealth.cummax() - 1


def performance_metrics(rp, rf, rm, rb=None):
    """Metrics on monthly data, sample standard deviations.

    rp: strategy returns, rf: monthly risk-free, rm: market (^SP500TR),
    rb: target-date fund of the same generation (None for benchmark columns)."""
    ex = rp - rf
    exm = rm - rf
    capm = ols(ex, exm)
    if np.allclose(rp.to_numpy(), rm.to_numpy()):   # the market itself: beta 1, alpha 0 by construction
        capm.update(alpha=0.0, beta=1.0, t_alpha=np.nan)
    wealth = wealth_index(rp)
    m = {"Annualized average return": 12 * rp.mean(),
         "CAGR": (1 + rp).prod() ** (12 / len(rp)) - 1,
         "Annualized volatility": np.sqrt(12) * rp.std(ddof=1),
         "Sharpe ratio": np.sqrt(12) * ex.mean() / ex.std(ddof=1),
         "Beta vs S&P 500 TR": capm["beta"],
         "Alpha vs S&P 500 TR (ann.)": 12 * capm["alpha"],
         "t-stat alpha vs S&P 500 TR": capm["t_alpha"],
         "Max drawdown": drawdown(wealth).min(),
         "Final value of USD 10,000": INITIAL_INVESTMENT_USD * wealth.iloc[-1],
         "Months": len(rp)}
    if rb is not None:
        tdf = ols(ex, rb - rf)
        active = rp - rb
        m.update({"Alpha vs target-date fund (ann.)": 12 * tdf["alpha"],
                  "t-stat alpha vs target-date fund": tdf["t_alpha"],
                  "Beta vs target-date fund": tdf["beta"],
                  "Information ratio vs target-date fund": np.sqrt(12) * active.mean() / active.std(ddof=1),
                  "t-stat active return vs target-date fund": active.mean() / (active.std(ddof=1) / np.sqrt(len(active))),
                  "Tracking error vs target-date fund": np.sqrt(12) * active.std(ddof=1)})
    return m


def rolling_beta(rp, rf, rm, window=ROLLING_WINDOW):
    """Rolling beta on excess returns (cov/var = OLS slope), not annualized."""
    ex, exm = rp - rf, rm - rf
    return ex.rolling(window).cov(exm) / exm.rolling(window).var()


def window_stats(returns, start, end):
    """Cumulative return and max drawdown inside a calendar window."""
    r = returns.loc[start:end]
    w = pd.concat([pd.Series(1.0, index=[r.index[0] - pd.offsets.MonthEnd(1)]), (1 + r).cumprod()])
    return {"Cumulative return": w.iloc[-1] - 1, "Max drawdown": drawdown(w).min()}


def calendar_year_returns(returns):
    g = (1 + returns).groupby(returns.index.year).prod() - 1
    counts = returns.groupby(returns.index.year).size()
    return g, counts


# %% [pipeline]
def run_case(panel, start_age, cost_bps=COST_BPS, glide_kind="stepped",
             include_initial_cost=False, tdf=None, static_share=None):
    """Full backtest for one investor: portfolio, its target-date fund and the market.

    Uses the longest common sample in which the 7 ETFs, the fund, the market
    and the risk-free rate are all available."""
    tdf = tdf or TDF_BY_START_AGE[start_age]
    cols = ASSETS + [tdf, MARKET_TICKER, "RF"]
    sample = common_sample(panel, cols)
    months = sample.index
    end_age = age_in_holding_year(months[-1], start_age)
    if glide_kind == "static":
        glide = make_glide("static", constant=static_share)
    elif glide_kind == "linear":
        glide = make_glide("linear", start_age=start_age, end_age=end_age)
    else:
        glide = make_glide("stepped")
    targets = target_schedule(months, start_age, glide)
    bt = run_backtest(sample[ASSETS], targets, cost_bps=cost_bps,
                      include_initial_cost=include_initial_cost)
    rp = bt["result"]["return"].rename("Portfolio")
    rb, rm, rf = sample[tdf], sample[MARKET_TICKER], sample["RF"]
    metrics = {"Portfolio": performance_metrics(rp, rf, rm, rb),
               tdf: performance_metrics(rb, rf, rm),
               "S&P 500 TR": performance_metrics(rm, rf, rm)}
    returns = pd.DataFrame({"Portfolio": rp, tdf: rb, "S&P 500 TR": rm})
    roll = pd.DataFrame({"Portfolio": rolling_beta(rp, rf, rm),
                         tdf: rolling_beta(rb, rf, rm)})
    res = bt["result"]
    turnover_years = res.loc[res["turnover"] > 0]
    return {"start_age": start_age, "end_age": end_age, "tdf": tdf,
            "sample_start": months[0], "sample_end": months[-1],
            "full_sample": (months[0] == pd.Timestamp(FIRST_RETURN_MONTH)
                            and months[-1] == pd.Timestamp(LAST_RETURN_MONTH)),
            "returns": returns, "rf": rf, "wealth": wealth_index(returns),
            "metrics": pd.DataFrame(metrics), "rolling_beta": roll,
            "weights": bt["weights"], "pretrade": bt["pretrade"], "targets": targets,
            "engine": res,
            "avg_turnover": float(turnover_years["turnover"].mean()) if len(turnover_years) else 0.0,
            "total_cost": float(res["cost"].sum()),
            "avg_growth_share": average_growth_share(months, start_age, glide)}


def current_allocation(start_age, as_of=LAST_RETURN_MONTH):
    """Target weights in force at the end of the sample for an investor of start_age in 2006."""
    age = age_in_holding_year(as_of, start_age)
    return age, weights_from_growth_share(stepped_growth_share(age))
