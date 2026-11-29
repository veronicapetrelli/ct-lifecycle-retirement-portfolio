"""Unit tests on synthetic data: weights, calendar, drift, rebalancing, costs,
look-ahead and metric formulas. Synthetic returns are test fixtures only."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import strategy as S  # noqa: E402

MONTHS = pd.date_range(S.FIRST_RETURN_MONTH, S.LAST_RETURN_MONTH, freq="ME")


def synthetic_panel(seed=0):
    rng = np.random.default_rng(seed)
    cols = S.ALL_TICKERS
    vols = {t: 0.045 for t in cols}
    vols.update({"AGG": 0.012, "TIP": 0.015, "GLD": 0.05, "EEM": 0.065})
    data = {t: rng.normal(0.006, vols[t], len(MONTHS)) for t in cols}
    panel = pd.DataFrame(data, index=MONTHS)
    panel["RF"] = 0.0015
    return panel


# ---------------------------------------------------------------- calendar
def test_sample_length_and_bounds():
    assert len(MONTHS) == 244
    assert MONTHS[0] == pd.Timestamp("2006-07-31")
    assert MONTHS[-1] == pd.Timestamp("2026-10-31")


def test_month_end_relabel():
    idx = S.to_month_end(["2006-06-01", "2026-10-01"])
    assert list(idx) == [pd.Timestamp("2006-06-30"), pd.Timestamp("2026-10-31")]


def test_age_in_holding_year():
    assert S.age_in_holding_year("2006-07-31", 25) == 25
    assert S.age_in_holding_year("2007-06-30", 25) == 25
    assert S.age_in_holding_year("2007-07-31", 25) == 26
    assert S.age_in_holding_year("2026-06-30", 25) == 44
    assert S.age_in_holding_year("2026-07-31", 25) == 45
    assert S.age_in_holding_year("2026-10-31", 45) == 65


# ---------------------------------------------------------------- weights
@pytest.mark.parametrize("age,g", [(25, .95), (29, .95), (30, .90), (35, .85), (40, .75),
                                   (45, .65), (50, .55), (55, .45), (60, .35), (65, .30), (70, .30)])
def test_stepped_path(age, g):
    assert S.stepped_growth_share(age) == pytest.approx(g)


def test_weights_match_group_table():
    w25 = S.weights_from_growth_share(0.95)
    w65 = S.weights_from_growth_share(0.30)
    assert w25["VTI"] == pytest.approx(0.95 * 0.95 * 0.55)        # 49.6%
    assert w25["AGG"] == pytest.approx(0.95 * 0.05 * 0.75)        # 3.6%
    assert w65["AGG"] == pytest.approx(0.95 * 0.70 * 0.75)        # 49.9%
    for w in (w25, w65):
        assert w["GLD"] == pytest.approx(0.05)
        assert w.sum() == pytest.approx(1.0)
        assert (w >= 0).all()


def test_schedule_steps_change_only_in_july():
    tw1 = S.target_schedule(MONTHS, 25)
    g1 = (tw1[list(S.GROWTH_WEIGHTS)].sum(axis=1) / 0.95).round(10)
    expected = {"2006-07-31": .95, "2011-06-30": .95, "2011-07-31": .90, "2016-07-31": .85,
                "2021-07-31": .75, "2026-06-30": .75, "2026-07-31": .65, "2026-10-31": .65}
    for d, g in expected.items():
        assert g1[d] == pytest.approx(g)
    changes = g1[g1.diff().fillna(0) != 0].index
    assert all(m.month == 7 for m in changes)
    assert [m.year for m in changes] == [2011, 2016, 2021, 2026]
    tw2 = S.target_schedule(MONTHS, 45)
    g2 = tw2[list(S.GROWTH_WEIGHTS)].sum(axis=1) / 0.95
    assert g2.iloc[0] == pytest.approx(.65) and g2.iloc[-1] == pytest.approx(.30)
    assert g2["2021-07-31"] == pytest.approx(.35)


def test_average_growth_share_matches_group_estimate():
    assert S.average_growth_share(MONTHS, 25) == pytest.approx((60 * (95 + 90 + 85 + 75) + 4 * 65) / 244 / 100)
    assert S.average_growth_share(MONTHS, 45) == pytest.approx((60 * (65 + 55 + 45 + 35) + 4 * 30) / 244 / 100)


def test_linear_path_same_end_points():
    lin = S.make_glide("linear", start_age=25, end_age=45)
    assert lin(25) == pytest.approx(.95) and lin(45) == pytest.approx(.65)
    assert lin(35) == pytest.approx(.80)


# ---------------------------------------------------------------- engine
def test_hand_computed_months_including_rebalancing():
    panel = synthetic_panel(1)
    tw = S.target_schedule(MONTHS, 25)
    bt = S.run_backtest(panel[S.ASSETS], tw, cost_bps=5)
    res = bt["result"]
    R = panel[S.ASSETS]
    # Month 1 (Jul 2006): initial target weights times returns.
    w0 = tw.iloc[0].values
    assert res["return"].iloc[0] == pytest.approx(w0 @ R.iloc[0].values, abs=1e-14)
    # Month 2 (Aug 2006): drifted weights.
    h = w0 * (1 + R.iloc[0].values)
    w1 = h / h.sum()
    assert np.allclose(bt["weights"].iloc[1].values, w1)
    assert res["return"].iloc[1] == pytest.approx(w1 @ R.iloc[1].values, abs=1e-14)
    # June 2007: drift through the year, then rebalance with 5 bps on one-way turnover.
    h = w0.copy()
    for t in range(12):                     # Jul 2006 .. Jun 2007
        v_prev = h.sum()
        h = h * (1 + R.iloc[t].values)
    pre = h / h.sum()
    target_jul = tw.loc["2007-07-31"].values
    turnover = 0.5 * np.abs(target_jul - pre).sum()
    cost = 0.0005 * turnover * h.sum()
    ret_june = (h.sum() - cost) / v_prev - 1
    jun = pd.Timestamp("2007-06-30")
    assert res.loc[jun, "turnover"] == pytest.approx(turnover, abs=1e-14)
    assert res.loc[jun, "return"] == pytest.approx(ret_june, abs=1e-14)
    assert np.allclose(bt["pretrade"].loc[jun].values, pre)
    assert np.allclose(bt["weights"].loc["2007-07-31"].values, target_jul)


def test_weights_drift_between_rebalancings():
    panel = synthetic_panel(2)
    tw = S.target_schedule(MONTHS, 25)
    bt = S.run_backtest(panel[S.ASSETS], tw, cost_bps=5)
    w = bt["weights"]
    july = w.index.month == 7
    assert np.allclose(w[july].values, tw[july].values)           # reset each July
    other = ~july
    assert np.abs(w[other].values - tw[other].values).max() > 1e-3  # drift elsewhere


def test_engine_differs_from_hidden_monthly_rebalancing():
    panel = synthetic_panel(3)
    tw = S.target_schedule(MONTHS, 25)
    bt = S.run_backtest(panel[S.ASSETS], tw, cost_bps=0)
    naive = (tw.values * panel[S.ASSETS].values).sum(axis=1)
    assert np.abs(bt["result"]["return"].values - naive).max() > 1e-4


def test_rebalancing_only_in_june_and_costs_only_then():
    panel = synthetic_panel(4)
    tw = S.target_schedule(MONTHS, 45)
    res = S.run_backtest(panel[S.ASSETS], tw, cost_bps=5)["result"]
    traded = res[res["turnover"] > 0]
    assert set(traded.index.month) == {6}
    assert len(traded) == 20                                          # June 2007 .. June 2026
    assert (res.loc[res.index.month != 6, "cost"] == 0).all()


def test_zero_cost_vs_cost_and_monotonicity():
    panel = synthetic_panel(5)
    tw = S.target_schedule(MONTHS, 25)
    finals = [S.run_backtest(panel[S.ASSETS], tw, cost_bps=c)["result"]["value"].iloc[-1]
              for c in (0, 5, 10, 20)]
    assert all(a > b for a, b in zip(finals, finals[1:]))


def test_initial_cost_option():
    panel = synthetic_panel(6)
    tw = S.target_schedule(MONTHS, 25)
    a = S.run_backtest(panel[S.ASSETS], tw, cost_bps=5)["result"]
    b = S.run_backtest(panel[S.ASSETS], tw, cost_bps=5, include_initial_cost=True)["result"]
    assert (1 + b["return"].iloc[0]) == pytest.approx((1 + a["return"].iloc[0]) * (1 - 0.0005))
    assert b["value"].iloc[-1] == pytest.approx(a["value"].iloc[-1] * (1 - 0.0005))


def test_no_look_ahead_future_shock_does_not_change_past():
    panel = synthetic_panel(7)
    cut = pd.Timestamp("2015-03-31")
    shocked = panel.copy()
    rng = np.random.default_rng(99)
    future = shocked.index > cut
    shocked.loc[future, S.ASSETS] = rng.normal(0, 0.2, (future.sum(), len(S.ASSETS)))
    tw_a = S.target_schedule(panel.index, 25)
    tw_b = S.target_schedule(shocked.index, 25)
    pd.testing.assert_frame_equal(tw_a, tw_b)                       # targets ignore prices
    a = S.run_backtest(panel[S.ASSETS], tw_a)
    b = S.run_backtest(shocked[S.ASSETS], tw_b)
    pd.testing.assert_frame_equal(a["result"].loc[:cut], b["result"].loc[:cut])
    pd.testing.assert_frame_equal(a["weights"].loc[:cut], b["weights"].loc[:cut])


def test_weights_used_in_month_t_known_at_end_of_t_minus_1():
    panel = synthetic_panel(8)
    tw = S.target_schedule(MONTHS, 25)
    bt = S.run_backtest(panel[S.ASSETS], tw)
    t = 50
    altered = panel.copy()
    altered.iloc[t, :] = altered.iloc[t, :] + 0.3                  # change only month t returns
    bt2 = S.run_backtest(altered[S.ASSETS], tw)
    assert np.allclose(bt["weights"].iloc[t].values, bt2["weights"].iloc[t].values)


# ---------------------------------------------------------------- metrics
def test_metric_formulas():
    panel = synthetic_panel(9)
    rp, rf, rm, rb = panel["VTI"], panel["RF"], panel["^SP500TR"], panel["VTIVX"]
    m = S.performance_metrics(rp, rf, rm, rb)
    ex, exm = rp - rf, rm - rf
    assert m["Annualized average return"] == pytest.approx(12 * rp.mean())
    assert m["Annualized volatility"] == pytest.approx(np.sqrt(12) * rp.std(ddof=1))
    assert m["Sharpe ratio"] == pytest.approx(np.sqrt(12) * ex.mean() / ex.std(ddof=1))
    beta_cv = np.cov(ex, exm, ddof=1)[0, 1] / exm.var(ddof=1)        # Lecture 3 formula
    assert m["Beta vs S&P 500 TR"] == pytest.approx(beta_cv)
    assert m["Alpha vs S&P 500 TR (ann.)"] == pytest.approx(12 * (ex.mean() - beta_cv * exm.mean()))
    act = rp - rb
    assert m["Information ratio vs target-date fund"] == pytest.approx(np.sqrt(12) * act.mean() / act.std(ddof=1))
    assert m["CAGR"] == pytest.approx((1 + rp).prod() ** (12 / 244) - 1)
    assert m["Max drawdown"] <= 0
    mm = S.performance_metrics(rm, rf, rm)
    assert mm["Beta vs S&P 500 TR"] == pytest.approx(1.0)
    assert mm["Alpha vs S&P 500 TR (ann.)"] == pytest.approx(0.0, abs=1e-12)


def test_ols_matches_numpy_polyfit_and_tstat():
    rng = np.random.default_rng(10)
    x = rng.normal(0, 0.04, 240)
    y = 0.002 + 0.7 * x + rng.normal(0, 0.01, 240)
    o = S.ols(y, x)
    b, a = np.polyfit(x, y, 1)
    assert o["beta"] == pytest.approx(b) and o["alpha"] == pytest.approx(a)
    try:
        import statsmodels.api as sm
        fit = sm.OLS(y, sm.add_constant(x)).fit()
        assert o["t_alpha"] == pytest.approx(fit.tvalues[0])
        assert o["se_beta"] == pytest.approx(fit.bse[1])
    except ImportError:
        pass


def test_wealth_index_starts_at_one_and_drawdown():
    r = pd.Series([0.1, -0.2, 0.05], index=MONTHS[:3])
    w = S.wealth_index(r)
    assert w.iloc[0] == 1.0 and w.index[0] == pd.Timestamp(S.INVESTMENT_DATE)
    dd = S.drawdown(w)
    assert dd.min() == pytest.approx(0.88 / 1.1 - 1)
    # a first-month loss must count as drawdown from the starting value of 1
    r2 = pd.Series([-0.1, 0.05], index=MONTHS[:2])
    assert S.drawdown(S.wealth_index(r2)).min() == pytest.approx(-0.1)


def test_window_stats():
    r = pd.Series(0.0, index=MONTHS)
    r["2008-10-31"] = -0.2
    r["2008-11-30"] = 0.1
    st = S.window_stats(r, "2007-11-30", "2009-02-28")
    assert st["Cumulative return"] == pytest.approx(0.8 * 1.1 - 1)
    assert st["Max drawdown"] == pytest.approx(-0.2)


def test_quantstats_agreement():
    qs = pytest.importorskip("quantstats")
    panel = synthetic_panel(11)
    rp, rf, rm, rb = panel["VTI"], panel["RF"], panel["^SP500TR"], panel["VTIVX"]
    m = S.performance_metrics(rp, rf, rm, rb)
    ex, exm = rp - rf, rm - rf
    assert qs.stats.volatility(rp, periods=12, annualize=True) == pytest.approx(m["Annualized volatility"], rel=1e-9)
    assert qs.stats.sharpe(ex, rf=0, periods=12, annualize=True) == pytest.approx(m["Sharpe ratio"], rel=1e-9)
    g = qs.stats.greeks(ex, exm, periods=12)
    assert g["beta"] == pytest.approx(m["Beta vs S&P 500 TR"], rel=1e-9)
    assert g["alpha"] == pytest.approx(m["Alpha vs S&P 500 TR (ann.)"], rel=1e-6)
    ir_m = qs.stats.information_ratio(rp, rb)
    assert ir_m * np.sqrt(12) == pytest.approx(m["Information ratio vs target-date fund"], rel=1e-9)


# ---------------------------------------------------------------- pipeline
def test_run_case_official_and_late_fund():
    panel = synthetic_panel(12)
    case = S.run_case(panel, 25)
    assert case["tdf"] == "VTIVX" and case["full_sample"]
    assert case["end_age"] == 45
    assert case["wealth"].iloc[0].eq(1.0).all()
    late = panel.copy()
    late.loc[:"2006-12-31", "VTHRX"] = np.nan
    c40 = S.run_case(late, 40)
    assert c40["sample_start"] == pd.Timestamp("2007-01-31") and not c40["full_sample"]


def test_current_allocation():
    age, w = S.current_allocation(25)
    assert age == 45 and w["AGG"] == pytest.approx(0.95 * 0.35 * 0.75)
    age, w = S.current_allocation(45)
    assert age == 65 and w["VTI"] == pytest.approx(0.95 * 0.30 * 0.55)
