"""The five report pages. Numbers in text boxes are read from data/powerbi/facts.csv."""
import pandas as pd

from .bi_visuals import (INK, MUTED, PALE, RUST, bars, card, colour, field, footer, lines, new_page, only, slicer, table, textbox)
from .export_bi import OUT

NOTE = "Differences are associations, not causes. Not a medical tool."
SHARE = ["Finished trials", "Stopped early", "95% interval"]
LIMITS = ("Lower 95% limit", "Upper 95% limit")


def fact(name):
    return pd.read_csv(OUT / "facts.csv", dtype=str).set_index("Fact").Value[name]


def panel(page, name, box, title, paragraphs):
    """A shaded box with a heading and short paragraphs."""
    gap = (" ", 5, INK, False)
    textbox(page, name, box, [(title, 12, INK, True)] + [y for x in paragraphs for y in (gap, (x, 10, INK, False))], PALE, 8)


def overview():
    p = "p1"
    new_page(p, "Overview", "How often do Phase 2-3 cancer trials stop early?",
             "Trials started 2008-2020 on ClinicalTrials.gov. Finished means completed, terminated or withdrawn.",
             ("phase", "sponsor", "cancer", "year"))
    for i, (n, t, c) in enumerate((("s_phase", "Phase", "Phase"), ("s_spon", "Sponsor", "Sponsor"),
                                   ("s_type", "Cancer type", "Cancer type"), ("s_year", "Trials", "Start year"))):
        slicer(p, n, (32 + i * 308, 84, 292, 62), t, c)
    for i, (n, m) in enumerate((("c_fin", "Finished trials"), ("c_stop", "Stopped early"),
                                ("c_share", "Share stopped early"), ("c_ci", "95% interval"))):
        card(p, n, (32 + i * 308, 148, 292, 84), m)
    one = {"Share stopped early": None}
    bars(p, "phase", (32, 238, 376, 212), ("Phase", "Phase"), one, "Share stopped early by phase", LIMITS, SHARE, by_value=False)
    bars(p, "sponsor", (416, 238, 400, 212), ("Sponsor", "Sponsor"), one, "Share stopped early by sponsor", LIMITS, SHARE)
    bars(p, "cancer", (824, 238, 424, 456), ("Cancer type", "Cancer type"), one, "Share stopped early by cancer type", LIMITS, SHARE)
    lines(p, "year", (32, 458, 784, 236), ("Trials", "Start year"),
          {"Share stopped early": "Of finished trials", "Share of registered": "Of all registered trials"},
          "Share stopped early by start year", ["Registered trials"] + SHARE)
    footer(p, "Lines on bars show 95% confidence intervals. Shares are hidden below 30 trials. " + NOTE)
    return p


def reasons():
    p = "p2"
    new_page(p, "Why they stop", "What reasons do sponsors give for stopping early?",
             "Keyword groups of the reasons sponsors wrote. They show what was stated, which may be incomplete.",
             ("why", "who", "words"), [only("Trials", "Status", ["Terminated", "Withdrawn"])])
    for i, (n, t, c) in enumerate((("s_why", "Reason", "Reason"), ("s_phase", "Phase", "Phase"),
                                   ("s_spon", "Sponsor", "Sponsor"), ("s_stat", "Trials", "Status"))):
        slicer(p, n, (32 + i * 246, 84, 238, 62), t, c)
    card(p, "c_stop", (1016, 82, 232, 68), "Trials giving reason", "Stopped trials selected", 16)
    bars(p, "why", (32, 156, 604, 384), ("Reason", "Reason"), {"Share giving reason": None}, "Share of stopped trials giving each reason", None,
         ["Trials giving reason", "Stopped early", "Reason 95% interval"], inside=False)
    bars(p, "who", (644, 156, 604, 384), ("Reason", "Reason"),
         {"Industry giving reason": "Industry", "Universities giving reason": "Universities, hospitals and other"},
         "Industry against universities", inside=False, label_size=8)
    table(p, "words", (32, 548, 1216, 144), [("Trial reasons", "NCT ID"), ("Trial reasons", "Reason"), ("Trial reasons", "Words", "Sponsor's own words")],
          "Sponsors' own words", ("Trial reasons", "NCT ID"), (110, 200, 860))
    footer(p, f"Trials can give several reasons. Hover on the left chart for 95% intervals. The right chart ignores the sponsor filter. Hidden below 30 trials. {NOTE}")
    return p


def risk_model():
    p = "p3"
    new_page(p, "Risk model", "Can registration details predict which trials stop early?",
             f"Only weakly. Tested once on {fact('Test trials')} trials started 2018-2020, after training on 2008-2015.")
    for i, (n, m) in enumerate((("c_top", "Riskiest 10% that stopped early"), ("c_all", "All test trials that stopped early"),
                                ("c_found", "Early stops found in riskiest 10%"), ("c_auc", "ROC-AUC (guessing scores 0.5)"))):
        card(p, n, (32 + i * 308, 84, 292, 84), m)
    bars(p, "top", (32, 176, 448, 208), ("Model results", "Model"), {"Riskiest 10% share": None}, "Stopped early in each model's riskiest 10%",
         ("Riskiest 10% lower limit", "Riskiest 10% upper limit"), by_value=False)
    table(p, "scores", (488, 176, 760, 148), [("Model results", c) for c in ("Model", "ROC-AUC", "PR-AUC", "Brier score")],
          "Scores against the baseline, with 95% intervals", ("Model results", "Model"), (190, 180, 180, 180))
    textbox(p, "read", (488, 330, 760, 54), [
        ("ROC-AUC: chance that a stopped trial is ranked above a completed one. PR-AUC: how well the riskiest-ranked trials match real stops. "
         "Higher is better for both. Brier score: error of the predicted risk, lower is better.", 10, INK, False)], PALE, 8)
    lines(p, "cal", (32, 392, 604, 300), ("Calibration", "Risk group"), {"Actual share": "Actually stopped early", "Predicted risk": "Predicted"},
          "Predicted and actual share, from lowest risk (1) to highest (10)", limits=("Actual lower limit", "Actual upper limit"))
    bars(p, "drivers", (644, 392, 604, 300), ("Drivers", "Feature"), {"Drop in PR-AUC": None},
         "What the model relies on: PR-AUC lost when shuffled", inside=False)
    footer(p, f"Predicted risk averages {fact('Average predicted risk')}, which is too low, so use the ranking and not the percentage. "
              f"Not for decisions about a single trial. {NOTE}")
    return p


def india():
    p = "p4"
    new_page(p, "India", "Do trials with Indian sites stop early at a different rate?",
             "The evidence is thin. Finished trials grouped by the countries listed. This is not all Indian trials: many may be only in CTRI.")
    rust = [{"properties": {"fill": colour(RUST)}, "selector": {"data": [{"scopeId": {"Comparison": {
        "ComparisonKind": 0, "Left": field("India", "Site group"), "Right": {"Literal": {"Value": f"'{g}'"}}}}}]}}
        for g in ("India only", "India and other countries")]
    group = ("India", "Site group")
    bars(p, "share", (32, 88, 604, 296), group, {"India group share": None}, "Share stopped early (rust: with Indian sites)",
         ("India group lower limit", "India group upper limit"), by_value=False, points=rust)
    table(p, "counts", (644, 88, 604, 296), [group, ("India", "Registered"), ("India", "Finished"), ("India", "Stopped", "Stopped early"),
          ("India", "Interval", "95% interval"), ("India", "Unknown", "Status unknown")], "Trial counts and intervals", group, (170, 76, 70, 70, 110, 76))
    bars(p, "mix", (32, 392, 604, 300), group, {"Phase 3 share": "Phase 3", "Industry share": "Industry sponsor"},
         "The groups are not alike: share Phase 3 and industry", by_value=False, inside=False,
         pair=("#6D8980", "#34534A"))  # not teal and rust, which mean something else in the chart above
    panel(p, "read", (644, 392, 604, 300), "How to read this", [
        f"India only against one other country: the gap is {fact('India-only gap')}. But it rests on just {fact('India-only finished')} "
        f"finished trials, {fact('India-only stopped')} of which stopped early, and {fact('India-only unknown')} of registered ones have "
        "unknown status. Treat it as a hint, not a finding.",
        f"Several countries, with and without India: the gap is {fact('Multinational gap')}. The interval includes zero, so it is not clear evidence of a difference.",
        "Trials with Indian sites are more often Phase 3 and industry-run. Phase 3 trials stop early less often in general. These figures are not adjusted for that.",
        "Trials with no country listed are left out here, because they cannot be placed in a group."])
    footer(p, "Lines on bars show 95% confidence intervals. No model was trained on Indian trials. " + NOTE)
    return p


def method():
    p = "p5"
    new_page(p, "Method and limits", "Can these results be trusted?",
             f"Public data from ClinicalTrials.gov, downloaded {fact('Downloaded')}. Free tools only.")
    bars(p, "cohort", (32, 88, 520, 306), ("Cohort", "Step"), {"Trials at this step": None}, "Which trials were used", by_value=False, inside=False)
    table(p, "banned", (560, 88, 688, 306), [("Banned", "Left out of the model"), ("Banned", "Why")],
          "Details that give away the outcome, so the model never sees them", ("Banned", "Left out of the model"), (210, 440))
    panel(p, "how", (32, 402, 520, 290), "How it was done", [
        "Stopped early means terminated or withdrawn. It says nothing about whether a treatment works.",
        "The model trained on trials started 2008-2015, was chosen on 2016-2017, and was tested once on 2018-2020.",
        "It uses only fields filled in at registration, such as phase, sponsor type, cancer type, design and entry criteria.",
        f"Reasons were grouped with keyword rules. They match {fact('Rules match')} of 200 labels "
        f"{fact('Label origin')}."])
    panel(p, "limits", (560, 402, 688, 290), "Limits", [
        "The registry shows the latest version of each record, so some fields may have been edited after registration. How often is not measured here.",
        "Unfinished and unknown-status trials are left out. Most unfinished ones are recent, which makes the share for recent years look higher than it is.",
        "Some trials found by the cancer search may not be about cancer.",
        "Stated reasons are the sponsor's own account and may be incomplete.",
        "Intervals cover chance only, not mistakes in the records or in the grouping."])
    footer(p, NOTE)
    return p


PAGES = (overview, reasons, risk_model, india, method)
