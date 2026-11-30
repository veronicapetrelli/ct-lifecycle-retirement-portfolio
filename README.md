# Stepped Lifecycle Retirement Portfolio

Course project for **2270 Financial Modeling (Nova SBE)**. Moodle group: **CT**.
Members: Elena Gobbo, Luca Bortolato, Luca Cortellese, Nicholas Simonetta, Veronica Irma Petrelli.

* **Live app:** https://ct-lifecycle-portfolio.streamlit.app
* **Notebook (reproduces every number in the prospectus):** [`notebook/Lifecycle_Portfolio_Backtest.ipynb`](notebook/Lifecycle_Portfolio_Backtest.ipynb)

## What the strategy does

A lifecycle (target-date style) portfolio for a US retail investor who is 25 in 2026, saves for retirement in an IRA and plans to retire at 65. Base currency USD.

* **Gold:** GLD fixed at 5% of the portfolio.
* **Growth sleeve:** VTI 55%, EFA 31%, EEM 10%, VNQ 4%.
* **Defensive sleeve:** AGG 75%, TIP 25%.
* **Glide path** (growth share of the 95% outside gold), in five-year steps: 25: 95%, 30: 90%, 35: 85%, 40: 75%, 45: 65%, 50: 55%, 55: 45%, 60: 35%, 65: 30%.
* **Rebalancing:** once a year at the end of June, to the target valid from July. Weights drift with returns in between.
* **Costs:** 5 bps of one-way turnover, `0.5 * sum(|target - pre-trade weight|)`, at each rebalancing. No cost on the initial purchase in the base case.
* Long-only, no leverage, no cash. The target depends only on age and the calendar, so it cannot use future information.

## Evidence

Monthly data, July 2006 to October 2026 (244 months). Two backtests on the same market period:

| Backtest | Investor | Path walked | Benchmark |
|---|---|---|---|
| 1 | aged 25 in 2006 | 25 to 45 | VTIVX (Vanguard Target Retirement 2045) |
| 2 | aged 45 in 2006 | 45 to 65 | VTTVX (Vanguard Target Retirement 2025) |

The S&P 500 Total Return index (^SP500TR) is the market for alpha and beta. Risk-free: FRED TB3MS, monthly rate TB3MS/100/12.

## The app

The app lets a prospective investor change a meaningful assumption and immediately see the resulting performance and the comparison with the benchmark:

* **Investor's age in July 2006** (25 to 45, step 5): each age walks a different 20-year stretch of the same glide path. The benchmark is the Vanguard target-date fund closest to retirement at 65: 25 VTIVX, 30 VFORX, 35 VTTHX, 40 VTHRX, 45 VTTVX. If a fund does not cover the full period, all series use the common sample and the app says so.
* **Trading cost at each yearly rebalancing** (0 to 15 bps, default 5).
* Two buttons restore the prospectus cases (age 25 and age 45, 5 bps).

The page opens with a short description of the strategy, the scenario controls, five headline figures (final value of USD 10,000, growth per year, volatility, worst fall, Sharpe ratio) with the difference from the benchmark fund, and a plain-language summary. Tabs then show performance (growth of the investment, calendar-year returns), how the portfolio invests (building blocks, glide path, rebalancing and costs), risk (drawdowns with zoom, crisis returns, rolling beta), all performance measures with explanations and CSV downloads, and the method and data.

Data are downloaded live (Yahoo Finance and FRED) and cached for 12 hours. If the live call fails (Yahoo often rate-limits cloud servers), the app falls back to the versioned snapshot in `data/` and shows a notice with the snapshot date. The snapshot is written by the notebook; it is never the notebook's data source.

## Run locally

```bash
git clone https://github.com/veronicapetrelli/ct-lifecycle-retirement-portfolio.git
cd ct-lifecycle-retirement-portfolio
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Tests (unit tests on synthetic data, notebook-module-app parity on the snapshot, and app tests for every scenario):

```bash
pip install pytest quantstats statsmodels
pytest -q
```

## Run the notebook

Open `notebook/Lifecycle_Portfolio_Backtest.ipynb` in Google Colab and choose *Runtime > Run all*. It installs `quantstats==0.0.86` (used only as a check), downloads all data through the APIs, runs both backtests, the checks and the robustness appendix, and writes `results_bundle/` (figures, tables, `results.json` and the app snapshot).

The notebook in this repository is the submitted version, saved with the outputs of the Colab run that produced the prospectus (data to October 2026); only the student numbers are left out. It was tested with yfinance 0.2.66 (the Colab default) and 1.8.0.

## Repository structure

| File | Content |
|---|---|
| `strategy.py` | Pure functions: data download and audit, target weights, backtest engine, metrics, pipeline |
| `app.py` | Streamlit interface and charts only (all numbers come from `strategy.py`) |
| `notebook/` | Self-contained Colab notebook with a synchronized copy of `strategy.py` |
| `data/` | Versioned snapshot for the app's fallback and the notebook's headline metrics used by the tests |
| `tests/` | Weights, calendar, drift, rebalancing, turnover, costs, look-ahead, metric formulas, QuantStats agreement, parity, app scenarios and controls |
| `requirements.txt` | Dependencies for Streamlit Community Cloud |

## Methodology notes

* Simple returns from adjusted closes (`auto_adjust=True`, distributions reinvested), last close of each month, labelled at month-end.
* Annualized average return = 12 x mean; CAGR; volatility = sqrt(12) x std (sample); Sharpe = sqrt(12) x mean(Rp - Rf) / std(Rp - Rf).
* CAPM alpha and beta: OLS of Rp - Rf on Rm - Rf (^SP500TR); alpha x 12, beta not annualized, t-stat of the monthly intercept. The same regression on the target-date fund gives the alpha vs the fund.
* Information ratio = sqrt(12) x mean(Rp - Rb) / std(Rp - Rb), vs the target-date fund; t-statistic of the mean active return = mean(Rp - Rb) / (std(Rp - Rb) / sqrt(n)) = IR x sqrt(years).
* 36-month rolling beta on excess returns; drawdown = wealth / running max - 1, with wealth = 1 on 30 June 2006.

## AI disclosure

Generative AI (Claude, by Anthropic) was used to support the coding of the backtest and the interactive application, and the drafting and editing of the prospectus. All code, figures, sources and assumptions were verified by the group, including an independent recomputation of the results. The group takes full responsibility for the analysis and conclusions.

*Historical simulation for a course project. Not investment advice.*
