"""The site must match the saved results, stay static and follow the wording rules."""
import json
import re
from html import unescape

import pandas as pd
import pytest

from src.build_site import SITE
from src.config import PROCESSED, REPORTS

pytestmark = pytest.mark.skipif(not (SITE / "index.html").exists(), reason="not built yet")


def page():
    return (SITE / "index.html").read_text(encoding="utf-8")


def rows(caption):
    """Table rows as lists of cell text, read back from the finished page."""
    table = next(t for t in re.findall(r"<table.*?</table>", page(), re.S) if caption in t)
    body = table.split("<tbody>")[1]
    return [[unescape(re.sub("<.*?>", "", c)) for c in re.findall(r"<t[hd].*?>(.*?)</t[hd]>", r)]
            for r in body.split("</tr>") if "<th" in r]


def data():
    text = (SITE / "data.js").read_text(encoding="utf-8")
    return json.loads(text.removeprefix("window.DATA = ").rstrip().removesuffix(";"))


def test_headline_numbers():
    q = json.loads((REPORTS / "data_quality.json").read_text())
    text = unescape(re.sub("<.*?>", "", page()))
    r = pd.read_csv(REPORTS / "stop_reasons.csv").set_index(["cut", "group"])
    assert f"all {q['cohort']:,} finished trials that started in 2008-2020, it is {q['stopped_early'] / q['cohort']:.1%}" in text
    assert f"in {r.share['all', 'slow recruitment']:.1%} of all {q['stopped_early']:,} stopped trials" in text
    assert f"there are {r.trials['withdrawn', 'slow recruitment']:,} of them" in text


def test_sample_is_real_and_has_the_same_mix():
    c = pd.read_parquet(PROCESSED / "cohort.parquet").set_index("nct_id")
    trials, text = data()["trials"], unescape(re.sub("<.*?>", "", page()))
    assert len({t["id"] for t in trials}) == 100
    for t in trials:
        r = c.loc[t["id"]]
        assert (t["title"], t["start"], t["status"]) == (r.title, r.start_year, r.post_status.lower())
        assert t["words"] is None or t["words"] == r.post_why_stopped
    for status, share in (c.post_status.value_counts() / len(c)).items():
        assert sum(t["status"] == status.lower() for t in trials) == round(100 * share)
    stopped = [t for t in trials if t["status"] != "completed"]
    assert f"{len(stopped)} of these 100 stopped early" in text
    assert f"{sum(t['status'] == 'withdrawn' for t in trials)} ended before anyone joined" in text
    assert f"{sum('slow recruitment' in t['reasons'] for t in stopped)} say recruitment was too slow" in text


def test_interactive_numbers_match_saved_files():
    d = data()
    r = pd.read_csv(REPORTS / "stop_reasons.csv").set_index(["cut", "group"])
    for cut, rows_ in d["reasons"].items():
        assert len(rows_) == 11
        for name, *numbers in rows_:
            assert numbers == pytest.approx(r.loc[(cut, name), ["share", "ci_low", "ci_high"]].tolist(), abs=1e-4)
    e = pd.read_csv(REPORTS / "exploration.csv", encoding="utf-8-sig")
    for i, breakdown in enumerate(("phase", "sponsor class", "cancer type")):
        for g in e[e.breakdown == breakdown].itertuples():
            hit = [c for c in d["cube"] if d["levels"][i][c[i]] == g.group]
            assert (sum(c[3] for c in hit), sum(c[4] for c in hit)) == (g.trials, g.stopped), g.group
    t = json.loads((REPORTS / "test_results.json").read_text())
    curve = {p: (n, k) for p, n, k in d["risk"]}
    assert curve[10] == (t["top10"]["trials"], t["top10"]["stopped"])
    assert curve[100][0] == t["test_trials"] and curve[100][1] / curve[100][0] == pytest.approx(d["testBase"])


def test_game_uses_real_test_pairs():
    d = data()
    p = pd.read_csv(REPORTS / "test_predictions.csv").set_index("nct_id")
    ids = [t["id"] for pair in d["pairs"] for t in pair]
    assert len(d["pairs"]) == 40 and len(set(ids)) == 80
    for pair in d["pairs"]:
        assert sorted(t["stopped"] for t in pair) == [0, 1] and pair[0]["risk"] != pair[1]["risk"]
        for t in pair:
            assert (t["stopped"], t["risk"]) == (p.stopped_early[t["id"]], p.predicted_risk[t["id"]])
    model_right = sum(max(pair, key=lambda t: t["risk"])["stopped"] for pair in d["pairs"])
    assert model_right == round(40 * d["auc"])
    # ROC-AUC really is the share of pairs ranked the right way round, with ties worth half.
    stopped, completed = (p.predicted_risk[p.stopped_early == v].to_numpy() for v in (1, 0))
    wins = sum((s > completed).sum() + (s == completed).sum() / 2 for s in stopped)
    assert wins / (len(stopped) * len(completed)) == pytest.approx(d["auc"], abs=1e-3)


def test_charts_match_saved_files():
    r = pd.read_csv(REPORTS / "stop_reasons.csv").query("cut == 'all'")
    assert {x[0].lower(): x[2] for x in rows("giving each reason")} == {g.lower(): f"{s:.1%}" for g, s in zip(r.group, r.share)}
    e = pd.read_csv(REPORTS / "exploration.csv", encoding="utf-8-sig").query("breakdown == 'phase'")
    assert {x[0]: x[2] for x in rows("by phase")} == {g: f"{s / n:.1%}" for g, s, n in zip(e.group, e.stopped, e.trials)}
    i = pd.read_csv(REPORTS.parent / "data" / "powerbi" / "india.csv")
    assert {x[0]: x[2] for x in rows("where the sites are")} == {g: f"{s / n:.1%}" for g, s, n in zip(i["Site group"], i.Stopped, i.Finished)}


def test_bars_are_drawn_to_scale():
    for table in re.findall(r'<table class="bars">.*?</table>', page(), re.S):
        pairs = re.findall(r"width:([\d.]+)%\"></i></td><td>([\d.]+)%", table)
        top = max(float(v) for _, v in pairs)
        assert len(pairs) >= 4 and all(abs(float(w) - 100 * float(v) / top) < 0.6 for w, v in pairs)


def test_page_loads_nothing_from_elsewhere():
    h = page()
    assert not re.search(r"<iframe|<form|https?://(?!clinicaltrials\.gov/|github\.com/harisankar-work/cancer-trials-early-stopping\b)", h)
    assert re.findall(r'<script src="(.*?)"', h) == ["data.js", "app.js"]
    code = (SITE / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"fetch\(|XMLHttp|cookie|innerHTML|import\s", code)
    assert set(re.findall(r"https?://[^\"/]+", code)) == {"http://www.w3.org", "https://clinicaltrials.gov"}
    for f in re.findall(r'(?:src|href)="([^":#]+)"', h):
        assert (SITE / f).exists(), f


def test_wording_rules():
    text = unescape(re.sub("<.*?>", " ", page())).lower()
    assert not re.search(r"\bfail|caused by|because of|\bnan\b|\bnone\b", text)
    assert "not a medical tool" in text and "—" not in text


def test_model_table_matches_the_power_bi_export():
    m = pd.read_csv(REPORTS.parent / "data" / "powerbi" / "model.csv").set_index("Model")
    base, chosen = m.loc["Always predict the average"], m.loc["Boosted trees (chosen)"]
    got = {r[0].split(" (")[0]: r[1:] for r in rows("later trials")}
    for name in ("ROC-AUC", "PR-AUC", "Brier score"):
        assert got[name] == [base[name], chosen[name]]
    assert got["Stopped early in riskiest 10%"] == [
        f"{x['Top share']:.1%} ({x['Top low']:.1%} to {x['Top high']:.1%})" for x in (base, chosen)]


def test_sentences_match_the_power_bi_facts():
    text = unescape(re.sub("<.*?>", "", page()))
    f = pd.read_csv(REPORTS.parent / "data" / "powerbi" / "facts.csv", dtype=str).set_index("Fact").Value
    for name in ("Riskiest 10% that stopped early", "All test trials that stopped early", "Average predicted risk",
                 "India-only gap", "Multinational gap", "India-only unknown", "Rules match", "Test trials"):
        assert f[name] in text, name
    r = pd.read_csv(REPORTS / "stop_reasons.csv").set_index(["cut", "group"]).share
    for group in ("sponsor or business decision", "slow recruitment"):
        assert all(f"{r[cut, group]:.1%}" in text for cut in ("industry", "universities"))
