# Stepped Lifecycle Retirement Portfolio

A rules-based retirement portfolio of seven ETFs that becomes safer as the investor ages, backtested on 20 years of market data and presented in an interactive app.

**[Open the live app](https://ct-lifecycle-portfolio.streamlit.app)** · **[Read the notebook](notebook/Lifecycle_Portfolio_Backtest.ipynb)** · Python, pandas, Streamlit, Altair, pytest

> Group project for **Financial Modeling** at Nova School of Business and Economics (Nova SBE), 2026. **Grade: 19/20.**

![The app's "How it invests" tab: the portfolio split into growth assets, defensive assets and gold, and the glide path that lowers the growth share from age 25 to 65](docs/app-allocation.png)

*The "How it invests" tab of the app. The free hosting pauses the app when nobody uses it: if you see a "gone to sleep" page, press the button and it restarts.*

## The strategy

The client is a US retail investor who is 25 in 2026, saves for retirement in an IRA and plans to retire at 65. Base currency USD.

* **Growth assets:** VTI 55%, EFA 31%, EEM 10%, VNQ 4%.
* **Defensive assets:** AGG 75%, TIP 25%.
* **Gold:** GLD, fixed at 5% of the portfolio.
* **Glide path** (growth share of the 95% outside gold), in five-year steps:

  | Age | 25 | 30 | 35 | 40 | 45 | 50 | 55 | 60 | 65 |
  |---|---|---|---|---|---|---|---|---|---|
  | Growth | 95% | 90% | 85% | 75% | 65% | 55% | 45% | 35% | 30% |

* **Rebalancing:** once a year at the end of June. Weights drift with the markets in between.
* **Costs:** 5 bps of one-way turnover at each rebalancing.
* Long-only, no leverage, no cash. The target depends only on age and the calendar, so it cannot use future information.

## The backtest

Monthly data from July 2006 to October 2026 (244 months), after trading costs. The same market period is walked by two investors, so that the whole glide path is tested:

| Backtest | Investor | Path walked | Benchmark |
|---|---|---|---|
| 1 | aged 25 in 2006 | 25 to 45 | VTIVX (Vanguard Target Retirement 2045) |
| 2 | aged 45 in 2006 | 45 to 65 | VTTVX (Vanguard Target Retirement 2025) |

**What we found.** The portfolio stayed close to the professionally managed Vanguard funds, finishing 0.6 to 0.8 percentage points a year behind them. For the investor approaching retirement it also took less risk: 9.0% volatility against 10.9%, and a worst fall of 33% against 42%, with practically the same Sharpe ratio (0.50 against 0.51). All the measures are in the app and in the notebook.

## My role

The project was developed by a team of five: Elena Gobbo, Luca Bortolato, Luca Cortellese, Nicholas Simonetta and me, Veronica Irma Petrelli.

I worked on every part of it: the design of the strategy and its assumptions, the backtest, the app and the written report. I also published this repository and maintain it.

## How it is built

* **One calculation engine.** `strategy.py` holds the data download, target weights, backtest and performance measures. The app only displays its results, and the notebook contains a synchronized copy.
* **62 automated tests** on weights, calendar, drift, rebalancing, costs, look-ahead, metric formulas and every scenario of the app, including that notebook, module and app show the same numbers.
* **Independent checks in the notebook:** metrics compared with QuantStats, both backtests recomputed from prices and units held, fund returns compared with those published by Vanguard.

In the app you can change the investor's starting age (25 to 45) and the trading cost (0 to 15 bps) and see at once how performance, allocation, risk and the comparison with the benchmark fund change.

| File | Content |
|---|---|
| `strategy.py` | Data, target weights, backtest engine, metrics |
| `app.py` | Streamlit interface and charts |
| `notebook/` | Full analysis with outputs, figures, robustness tests and checks |
| `data/` | Saved market data used by the app, and the notebook's headline results used by the tests |
| `tests/` | Strategy, parity and app tests |

## Run it yourself

```bash
git clone https://github.com/veronicapetrelli/ct-lifecycle-retirement-portfolio.git
cd ct-lifecycle-retirement-portfolio
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The sample period is fixed, so the app starts from the data saved in `data/`. To download the same period again from Yahoo Finance and FRED, start it with `APP_DATA_SOURCE=live streamlit run app.py`; if one of the two sources refuses the request, the app says so and uses the saved data.

Tests:

```bash
pip install pytest quantstats statsmodels
pytest -q
```

The notebook runs in Google Colab with *Runtime > Run all* and downloads its own data, so a new run needs both Yahoo Finance and FRED to accept the request (in December 2026 FRED was refusing some automated downloads). The saved outputs can be read without running it. The version here is the one submitted for the course, with its outputs; only the student numbers and a few internal code comments were removed.

## Methodology notes

* Simple returns from adjusted closes (distributions reinvested), last close of each month. Risk-free rate: FRED TB3MS / 100 / 12.
* Turnover = `0.5 * sum(|target - pre-trade weight|)`. No cost on the initial purchase in the base case.
* Annualized average return = 12 x mean; volatility = sqrt(12) x sample standard deviation; Sharpe = sqrt(12) x mean(Rp - Rf) / std(Rp - Rf).
* CAPM alpha and beta: OLS of Rp - Rf on Rm - Rf, with the S&P 500 Total Return index as the market. The same regression on the target-date fund gives the alpha against the fund.
* Information ratio = sqrt(12) x mean(Rp - Rb) / std(Rp - Rb), against the target-date fund.
* Drawdown = wealth / running maximum - 1. Rolling beta uses 36 months of excess returns.

## AI disclosure

Generative AI (Claude, by Anthropic) was used to support the coding of the backtest and the interactive application, and the drafting and editing of the prospectus. All code, figures, sources and assumptions were verified by the group, including an independent recomputation of the results. The group takes full responsibility for the analysis and conclusions.

*Historical simulation for a university course project. Not investment advice.*
