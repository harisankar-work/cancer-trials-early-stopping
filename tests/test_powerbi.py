import json

import pandas as pd
import pytest

from src.build_powerbi import PBI, REPORT, TABLES
from src.config import REPORTS
from src.export_bi import OUT

pytestmark = pytest.mark.skipif(not (OUT / "trials.csv").exists() or not PBI.exists(), reason="not built yet")


def test_export_matches_saved_results():
    t = pd.read_csv(OUT / "trials.csv")
    q = json.loads((REPORTS / "data_quality.json").read_text())
    assert t["NCT ID"].is_unique and len(t) == q["all_statuses"]
    assert t["Is finished"].sum() == q["cohort"] and t["Is stopped early"].sum() == q["stopped_early"]


def test_every_trial_finds_its_lookup_row():
    t = pd.read_csv(OUT / "trials.csv")
    for name in ("Phase", "Sponsor", "Cancer type"):
        x = pd.read_csv(OUT / TABLES[name][0])
        assert x[name].is_unique and set(t[name]) <= set(x[name])


def test_columns_match_the_model():
    for file, cols in TABLES.values():
        assert list(pd.read_csv(OUT / file, nrows=1)) == [c for c, _ in cols]


def test_visuals_stay_on_the_page():
    for f in REPORT.rglob("visual.json"):
        p = json.loads(f.read_text(encoding="utf-8"))["position"]
        assert p["x"] + p["width"] <= 1280 and p["y"] + p["height"] <= 720, f


def shares_from_export(status=None, sponsor=None):
    """What the reason measures calculate, redone in pandas."""
    t = pd.read_csv(OUT / "trials.csv").query("`Is stopped early` == 1")
    t = t[t.Status.eq(status) if status else t.Status.notna()]
    t = t[t.Sponsor.eq(sponsor) if sponsor else t.Sponsor.notna()]
    r = pd.read_csv(OUT / "trial_reasons.csv", keep_default_na=False)
    return r[r["NCT ID"].isin(t["NCT ID"])].groupby("Reason")["NCT ID"].nunique() / len(t)


@pytest.mark.parametrize("cut,chosen", [("all", {}), ("withdrawn", {"status": "Withdrawn"}), ("industry", {"sponsor": "Industry"}),
                                        ("universities", {"sponsor": "Universities, hospitals and other"})])
def test_reason_shares_match_saved_results(cut, chosen):
    saved = pd.read_csv(REPORTS / "stop_reasons.csv").query("cut == @cut and with_reason > 0")
    got = shares_from_export(**chosen)
    for x in saved.itertuples():
        assert got[x.group[0].upper() + x.group[1:]] == pytest.approx(x.share)


def test_model_and_india_tables_match_saved_results():
    test = json.loads((REPORTS / "test_results.json").read_text(encoding="utf-8"))
    m = pd.read_csv(OUT / "model.csv").set_index("Model")
    assert m.loc["Boosted trees (chosen)", "Top share"] == pytest.approx(test["models"]["boosted_trees"]["precision_top10"]["value"])
    saved, got = pd.read_csv(REPORTS / "india.csv").set_index("group"), pd.read_csv(OUT / "india.csv").set_index("Site group")
    assert (got.Finished == saved.trials[got.index]).all() and (got.Stopped == saved.stopped[got.index]).all()


def test_cohort_steps_add_up():
    c = pd.read_csv(OUT / "cohort.csv").Count
    assert c[0] - c[1] - c[2] == c[3]


def test_text_on_pages_follows_the_wording_rules():
    words = " ".join(f.read_text(encoding="utf-8").lower() for f in REPORT.rglob("visual.json"))
    assert "failed" not in words and "caused by" not in words


def test_queries_do_not_depend_on_each_other():
    """A shared parameter made the refresh fail now and then."""
    model = REPORT.parent / "trials.SemanticModel" / "definition"
    assert not (model / "expressions.tmdl").exists()
    assert all(str(OUT) in f.read_text(encoding="utf-8") for f in (model / "tables").glob("*.tmdl"))
