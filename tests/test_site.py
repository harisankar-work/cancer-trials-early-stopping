"""The site must match the saved results, stay static and follow the wording rules."""
import json
import re
from html import unescape

import pandas as pd
import pytest

from src.build_site import SITE
from src.config import REPORTS

pytestmark = pytest.mark.skipif(not (SITE / "index.html").exists(), reason="not built yet")


def page():
    return (SITE / "index.html").read_text(encoding="utf-8")


def rows(caption):
    """Table rows as lists of cell text, read back from the finished page."""
    table = next(t for t in re.findall(r"<table.*?</table>", page(), re.S) if caption in t)
    body = table.split("<tbody>")[1]
    return [[unescape(re.sub("<.*?>", "", c)) for c in re.findall(r"<t[hd].*?>(.*?)</t[hd]>", r)]
            for r in body.split("</tr>") if "<th" in r]


def test_headline_numbers():
    q = json.loads((REPORTS / "data_quality.json").read_text())
    shown = re.findall(r"<dd>(.*?)</dd>", page())
    slow = pd.read_csv(REPORTS / "stop_reasons.csv").query("cut == 'all' and group == 'slow recruitment'").share.item()
    assert shown == [f"{q['cohort']:,}", f"{q['stopped_early'] / q['cohort']:.1%}", f"{slow:.1%}"]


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


def test_page_is_static_and_files_exist():
    h = page()
    assert not re.search(r"<script|<iframe|<form|https?://(?!clinicaltrials\.gov/|github\.com/harisankar-work/cancer-trials-early-stopping\b)", h)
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
