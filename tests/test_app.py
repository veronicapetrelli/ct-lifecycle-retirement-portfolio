"""Tests for the Streamlit app (app.py).

1. The app runs without errors for every age (25-45) and several cost levels.
2. The headline cards, the full metric table and the crisis table show exactly
   the numbers produced by strategy.py for the selected scenario.
3. With the two prospectus cases, the numbers equal the notebook's results
   (data/reference_results.json).
4. The interactive controls (preset buttons, age selector) update the state."""
import json
import os
import re
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import strategy as S  # noqa: E402

DATA = os.path.join(REPO, "data")
REF = os.path.join(DATA, "reference_results.json")
HAS_SNAPSHOT = os.path.exists(os.path.join(DATA, "prices_monthly.csv")) and os.path.exists(REF)
pytestmark = pytest.mark.skipif(not HAS_SNAPSHOT, reason="snapshot or reference results not available")


@pytest.fixture(scope="module")
def panel():
    prices, tb3ms, _ = S.load_snapshot(DATA)
    return S.build_return_panel(prices, tb3ms)


def _patch_apptest_button_group():
    """AppTest (Streamlit 1.5x) assumes button groups hold a list, but a single-select
    st.segmented_control holds a scalar. Test-harness shim only; the app is unaffected."""
    et = pytest.importorskip("streamlit.testing.v1.element_tree")
    if getattr(et.ButtonGroup, "_ct_patched", False):
        return

    def indices(self):
        v = self.value
        vals = [] if v is None else (list(v) if isinstance(v, (list, tuple)) else [v])
        return [self.options.index(self.format_func(x)) for x in vals]

    et.ButtonGroup.indices = property(indices)
    et.ButtonGroup._ct_patched = True


@pytest.fixture()
def app():
    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    _patch_apptest_button_group()
    os.environ.pop("APP_DATA_SOURCE", None)          # default source: the versioned snapshot
    at = AppTest.from_file(os.path.join(REPO, "app.py"), default_timeout=180)
    at.run()
    assert not at.exception
    return at


def html_bodies(at):
    return [e.proto.body for e in at.get("html")]


def kpi_cards(at):
    """Parse the five headline cards: (portfolio value, difference tag) as displayed."""
    cards = [b for b in html_bodies(at) if 'class="kpi-v"' in b]
    out = []
    for b in cards:
        value = re.sub(r"<[^>]+>", "", b.split('class="kpi-v">')[1].split("</div>")[0]).strip()
        tag = re.sub(r"<[^>]+>", "", b.split('class="chip')[1].split(">", 1)[1].split("</span>")[0]).strip()
        assert "VTIVX:" not in b and 'class="kpi-b"' not in b          # benchmark row removed
        out.append((value, tag))
    return out


def expected_cards(m, tdf):
    """Portfolio value and the difference vs the benchmark fund: arrow + absolute difference."""
    p, b = m["Portfolio"], m[tdf]
    spec = [("Final value of USD 10,000", lambda v: f"{v:,.0f}", lambda d: f"USD {abs(d):,.0f}", 0.5),
            ("CAGR", lambda v: f"{100 * v:.2f}%", lambda d: f"{100 * abs(d):.2f} pp", 5e-5),
            ("Annualized volatility", lambda v: f"{100 * v:.1f}%", lambda d: f"{100 * abs(d):.1f} pp", 5e-4),
            ("Max drawdown", lambda v: f"{100 * v:.1f}%", lambda d: f"{100 * abs(d):.1f} pp", 5e-4),
            ("Sharpe ratio", lambda v: f"{v:.2f}", lambda d: f"{abs(d):.2f}", 5e-3)]
    out = []
    for key, fv, fd, eps in spec:
        d = p[key] - b[key]
        tag = "≈ about the same" if abs(d) < eps else f"{'▲' if d > 0 else '▼'} {fd(d)}"
        out.append((fv(p[key]), tag))
    return out


def same_cards(shown, expected):
    assert [v for v, _ in shown] == [v for v, _ in expected]
    for (_, tag), (_, exp) in zip(shown, expected):
        assert tag.startswith(exp), (tag, exp)


def set_scenario(at, age, cost):
    at.session_state.age = age
    at.session_state._age_prev = age
    at.session_state.cost = cost
    at.run()
    assert not at.exception


@pytest.mark.parametrize("age", list(S.TDF_BY_START_AGE))
@pytest.mark.parametrize("cost", [0, 5, 15])
def test_every_scenario_runs_and_matches_engine(app, panel, age, cost):
    set_scenario(app, age, cost)
    case = S.run_case(panel, age, cost_bps=float(cost))
    same_cards(kpi_cards(app), expected_cards(case["metrics"], case["tdf"]))
    bodies = html_bodies(app)
    order = [i for i, b in enumerate(bodies) if 'class="kpi-v"' in b or 'class="summary"' in b]
    assert 'class="summary"' in bodies[order[-1]]                     # cards come before the summary text
    summary = next(b for b in bodies if 'class="summary"' in b)
    assert f"USD {case['metrics'].loc['Final value of USD 10,000', 'Portfolio']:,.0f}" in summary
    assert case["tdf"] in summary


@pytest.mark.parametrize("label,age", list(S.OFFICIAL_CASES.items()))
def test_prospectus_cases_match_notebook(app, label, age):
    ref = json.load(open(REF))["cases"][label]["metrics"]
    tdf = S.TDF_BY_START_AGE[age]
    set_scenario(app, age, 5)
    same_cards(kpi_cards(app), expected_cards(ref, tdf))
    legend = next(b for b in html_bodies(app) if 'class="kpi-legend"' in b)
    assert tdf in legend and S.TDF_NAMES[tdf] in legend
    assert any(f"Prospectus {label}" in md.value for md in app.markdown)


def test_metric_table_shows_every_measure(app, panel):
    set_scenario(app, 45, 5)
    case = S.run_case(panel, 45, cost_bps=5.0)
    table = next(b for b in html_bodies(app) if 'class="mt"' in b)
    rows = re.findall(r"<tr><td>.*?</td><td class=\"port\">(.*?)</td><td>(.*?)</td><td>(.*?)</td>", table)
    assert len(rows) == len(case["metrics"].index) == 16
    shown = {v for r in rows for v in r}
    m = case["metrics"]
    for key in ["Sharpe ratio", "Beta vs S&P 500 TR", "Information ratio vs target-date fund",
                "t-stat alpha vs S&P 500 TR", "Beta vs target-date fund", "t-stat active return vs target-date fund"]:
        assert f"{m.loc[key, 'Portfolio']:.2f}" in shown
    for key in ["Annualized average return", "Alpha vs S&P 500 TR (ann.)", "Alpha vs target-date fund (ann.)",
                "Tracking error vs target-date fund"]:
        assert f"{100 * m.loc[key, 'Portfolio']:.2f}%" in shown


@pytest.mark.parametrize("label,age", list(S.OFFICIAL_CASES.items()))
def test_crisis_table_matches_notebook(app, label, age):
    set_scenario(app, age, 5)
    ref = [r for r in json.load(open(REF))["crises"] if r["Case"] == label]
    df = next(d.value for d in app.dataframe if "Crisis" in d.value.columns)
    col_for = {"Portfolio": "Lifecycle portfolio", S.TDF_BY_START_AGE[age]: f"{S.TDF_BY_START_AGE[age]} (benchmark fund)",
               "S&P 500 TR": "S&P 500 TR (US stocks)"}
    for r in ref:
        got = df.loc[df["Crisis"] == r["Window"], col_for[r["Series"]]].iloc[0]
        assert got == pytest.approx(r["Cumulative return"], abs=1e-12)


@pytest.mark.parametrize("age", [25, 30, 45])
def test_building_blocks_and_drift_match_engine(app, panel, age):
    """Donut boxes show each ETF's target weight on the whole portfolio; the drift note matches the engine."""
    set_scenario(app, age, 5)
    case = S.run_case(panel, age, cost_bps=5.0)
    _, target = S.current_allocation(age, case["sample_end"])
    blocks = next(md.value for md in app.markdown if 'class="bb-desk"' in md.value)
    mobile = blocks.split('class="bb-mob"')[1]
    for t, w in target.items():
        shown = f"{round(100 * w + 1e-9, 1):.1f}%"
        assert f"<b>{t}</b>" in mobile and f"<span>{shown}</span>" in mobile, (t, shown)
    assert sum(target) == pytest.approx(1.0)
    assert not any(d.value.columns.tolist()[:1] == ["ETF"] for d in app.dataframe)    # table removed
    drift_pp = 100 * (case["weights"].iloc[-1] - target).abs().max()
    assert any(f"no ETF was more than {drift_pp:.1f} percentage points" in c.value for c in app.caption)


def test_preset_buttons_restore_prospectus_cases(app):
    set_scenario(app, 35, 12)
    next(b for b in app.button if b.label == "Age 45").click().run()
    assert app.session_state.age == 45 and app.session_state.cost == 5
    next(b for b in app.button if b.label == "Age 25").click().run()
    assert app.session_state.age == 25 and app.session_state.cost == 5
    assert not app.exception


def test_age_selector_changes_scenario_and_cannot_be_emptied(app):
    age_ctrl = app.get("button_group")[0]
    age_ctrl.set_value(40).run()
    assert app.session_state.age == 40 and not app.exception
    assert "VTHRX" in next(b for b in html_bodies(app) if 'class="summary"' in b)
    app.get("button_group")[0].set_value(None).run()          # user clicks the selected age again
    assert not app.exception
    assert "VTHRX" in next(b for b in html_bodies(app) if 'class="summary"' in b)


def _drawdown_chart(at):
    """The drawdown chart's spec and its wide data table (Date + one column per line shown)."""
    import pyarrow as pa
    chart = next(c for c in at.get("arrow_vega_lite_chart") if "Below previous peak" in c.proto.spec)
    tables = [pa.ipc.open_stream(d.data.data).read_all().to_pandas() for d in chart.proto.datasets]
    wide = next(t for t in tables if "Date" in t.columns and "key" not in t.columns and "label" not in t.columns)
    return json.loads(chart.proto.spec), wide


def test_drawdown_zoom_controls(app, panel):
    set_scenario(app, 25, 5)
    spec, wide = _drawdown_chart(app)
    assert set(wide.columns) == {"Date", "p", "b", "m"}
    assert '"bind": "scales"' in json.dumps(spec)                                  # shift+wheel zoom and pan
    app.session_state.dd_years = (2008, 2009)
    app.session_state.dd_lines = ["p", "b"]
    app.run()
    assert not app.exception
    spec, wide = _drawdown_chart(app)
    assert set(wide.columns) == {"Date", "p", "b"}
    years = wide["Date"].dt.year if hasattr(wide["Date"], "dt") else wide["Date"].map(lambda d: d.year)
    assert years.min() == 2008 and years.max() == 2009
    case = S.run_case(panel, 25, cost_bps=5.0)
    full = S.drawdown(case["wealth"])["Portfolio"]
    assert wide["p"].to_numpy() == pytest.approx(full.loc["2008":"2009"].to_numpy())   # values not re-based
    app.session_state.dd_lines = []
    app.run()
    assert not app.exception
    assert any("Select at least one line" in i.value for i in app.info)
