"""Every result in the README must come from a saved file."""
import json
import re

import pandas as pd

from src.config import REPORTS, ROOT

TEXT = (ROOT / "README.md").read_text(encoding="utf-8")


def load(name):
    return json.loads((REPORTS / name).read_text(encoding="utf-8"))


def test_results_table():
    names = {"Always predict the average": "average", "Logistic regression": "logistic", "Boosted trees (chosen)": "boosted_trees"}
    for label, key in names.items():
        cells = [c.strip() for c in next(x for x in TEXT.splitlines() if x.startswith(f"| {label}")).strip("|").split("|")][1:]
        want = []
        for metric, f in (("precision_top10", ".1%"), ("pr_auc", ".3f"), ("roc_auc", ".3f"), ("brier", ".3f")):
            m = load("test_results.json")["models"][key][metric]
            want.append(f"{m['value']:{f}} ({m['ci'][0]:{f}} to {m['ci'][1]:{f}})")
        assert cells == want


def test_sentences():
    q, t, s = load("data_quality.json"), load("test_results.json"), load("stop_reasons.json")
    r = pd.read_csv(REPORTS / "stop_reasons.csv").set_index(["cut", "group"]).share
    e = pd.read_csv(REPORTS / "exploration.csv", encoding="utf-8-sig")
    phase = e[e.breakdown == "phase"].set_index("group").share
    i = pd.read_csv(ROOT / "data" / "powerbi" / "india.csv").set_index("Site group").loc["India only"]
    slow, business = "slow recruitment", "sponsor or business decision"
    n, p, z = q["cohort"], q["share_stopped_early"], 1.959964  # Wilson interval
    mid, half = (p + z*z/(2*n)) / (1 + z*z/n), z * (p*(1-p)/n + z*z/(4*n*n))**.5 / (1 + z*z/n)
    for want in (
        f"Of {n:,} finished trials", f"**{p:.1%} stopped early** (95% interval {mid-half:.1%} to {mid+half:.1%})",
        f"in {r['all', slow]:.1%} of stopped trials",
        f"{r['industry', business]:.1%} of stopped industry trials, against {r['universities', business]:.1%}",
        f"{r['industry', slow]:.1%} against {r['universities', slow]:.1%}",
        f"{phase['Phase 1/2']:.1%} of Phase 1/2 trials stopped early, against {phase['Phase 3']:.1%}",
        f"only {i.Finished} India-only trials have finished, and {i.Stopped} stopped early",
        f"Tested on {t['test_trials']:,} later trials",
        f"{t['mean_predicted']:.1%} on average, against {t['test_base_rate']:.1%} in reality",
        f"match {100 * s['exact_match_on_200']:.0f}% of 200",
    ):
        assert want in TEXT, want
    assert "unrelated or benign: 8.0%" in (REPORTS / "data_quality.md").read_text(encoding="utf-8")


SITE_URL = "https://cancer-trials-early-stopping.vercel.app/"


def test_links_and_wording():
    for f in re.findall(r"\]\(([^)]+)\)", TEXT):
        assert f == SITE_URL or (ROOT / f).exists(), f
    assert not re.search(r"\bfail|caused by|human-labelled", TEXT.lower())
    for m in re.findall(r"-m src\.(\w+)", TEXT):
        assert (ROOT / "src" / f"{m}.py").exists(), m


def test_label_wording_matches_the_review():
    """Nothing may claim a finished review unless every row has an answer."""
    s = load("stop_reasons.json")
    r = pd.read_csv(REPORTS / "relevance_review.csv", dtype=str, keep_default_na=False)
    finished = s["labels_checked_by_a_person"] == 200 and (r.your_label != "").all()
    assert ("reviewed them and agreed with all" in TEXT) == (finished and s["labels_changed"] == 0)
    assert s["label_origin"] in (ROOT / "site" / "index.html").read_text(encoding="utf-8")
