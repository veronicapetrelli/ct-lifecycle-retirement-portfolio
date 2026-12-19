"""Parity between the Colab notebook, strategy.py and the app.

1. The notebook's strategy cells are verbatim copies of strategy.py.
2. With default parameters, strategy.py on the versioned snapshot reproduces the
   notebook's numbers (data/reference_results.json holds the notebook's headline metrics).
3. The app runs on the snapshot and shows the same numbers."""
import json
import os
import re
import sys

import numpy as np
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import strategy as S  # noqa: E402

NB = os.path.join(REPO, "notebook", "Lifecycle_Portfolio_Backtest.ipynb")
DATA = os.path.join(REPO, "data")
REF = os.path.join(DATA, "reference_results.json")
HAS_SNAPSHOT = os.path.exists(os.path.join(DATA, "prices_monthly.csv")) and os.path.exists(REF)


def module_sections():
    src = open(os.path.join(REPO, "strategy.py")).read()
    parts = re.split(r"^# %% \[(\w+)\]\n", src, flags=re.M)
    return {parts[i]: parts[i + 1].rstrip() + "\n" for i in range(1, len(parts), 2)}


@pytest.mark.skipif(not os.path.exists(NB), reason="notebook not in repo")
def test_notebook_strategy_cells_match_module():
    nb = json.load(open(NB))
    sections = module_sections()
    found = {}
    for c in nb["cells"]:
        tags = c.get("metadata", {}).get("tags", [])
        tag = next((t for t in tags if t.startswith("strategy-")), None)
        if tag:
            src = c["source"] if isinstance(c["source"], str) else "".join(c["source"])
            body = src.split("\n", 1)[1]                  # drop the marker line
            found[tag[len("strategy-"):]] = body.rstrip() + "\n"
    assert set(found) == set(sections)
    for name in sections:
        assert found[name] == sections[name], f"notebook section '{name}' differs from strategy.py"


@pytest.mark.skipif(not HAS_SNAPSHOT, reason="snapshot or reference results not available")
def test_default_outputs_match_notebook():
    prices, tb3ms, _ = S.load_snapshot(DATA)
    panel = S.build_return_panel(prices, tb3ms)
    ref = json.load(open(REF))
    for label, age in S.OFFICIAL_CASES.items():
        case = S.run_case(panel, age, cost_bps=S.COST_BPS)
        for col, metrics in ref["cases"][label]["metrics"].items():
            for k, v in metrics.items():
                ours = case["metrics"].loc[k, col]
                if v is None or (isinstance(v, float) and np.isnan(v)):
                    assert np.isnan(ours)
                else:
                    assert ours == pytest.approx(v, rel=1e-9, abs=1e-12), (label, col, k)


@pytest.mark.skipif(not HAS_SNAPSHOT, reason="snapshot or reference results not available")
def test_app_default_view_matches_notebook():
    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    from test_app import _patch_apptest_button_group      # same harness shim, so this file also runs alone
    _patch_apptest_button_group()
    os.environ.pop("APP_DATA_SOURCE", None)          # default source: the versioned snapshot
    ref = json.load(open(REF))
    at = AppTest.from_file(os.path.join(REPO, "app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    for label, age in S.OFFICIAL_CASES.items():
        at.session_state.age = age
        at.session_state.cost = 5
        at.run()
        assert not at.exception
        final = ref["cases"][label]["metrics"]["Portfolio"]["Final value of USD 10,000"]
        cagr = ref["cases"][label]["metrics"]["Portfolio"]["CAGR"]
        cards = [e.proto.body for e in at.get("html") if 'class="kpi-v"' in e.proto.body]
        shown = [re.sub(r"<[^>]+>", "", c.split('class="kpi-v">')[1].split("</div>")[0]).strip() for c in cards]
        assert shown[0] == f"{final:,.0f}"            # "USD 10,000 became"
        assert shown[1] == f"{cagr:.2%}"              # "Growth per year" (CAGR)
