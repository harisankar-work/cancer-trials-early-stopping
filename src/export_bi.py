"""Clean CSV tables for Power BI.   python -m src.export_bi

Every number is read from a saved result file. Nothing is typed in by hand.
"""
import json

import pandas as pd

from .cancer_type import cancer_type
from .config import MODEL_STATUSES, PROCESSED, REPORTS, ROOT
from .explore import PHASE, SMALL, SPONSOR
from .india import ORDER
from .quality_report import pct
from .reasons import GROUPS

OUT = ROOT / "data" / "powerbi"
STATUS = {"COMPLETED": "Completed", "TERMINATED": "Terminated", "WITHDRAWN": "Withdrawn", "UNKNOWN": "Unknown"}
MODEL = {"average": "Always predict the average", "logistic": "Logistic regression", "boosted_trees": "Boosted trees (chosen)"}
TOP_DRIVERS = 8
upper_first = lambda s: s[0].upper() + s[1:]


def trials(every):
    """One row per registered trial, whatever its status."""
    done = every.post_status.isin(MODEL_STATUSES)
    return pd.DataFrame({
        "NCT ID": every.nct_id, "Title": every.title, "Start year": every.start_year,
        "Phase": every.phase.map(PHASE), "Sponsor": every.sponsor_class.map(SPONSOR).fillna(SMALL),
        "Cancer type": [cancer_type(t, c) for t, c in zip(every.title, every.conditions)],
        "Status": every.post_status.map(STATUS).fillna("Not finished"),
        "Is finished": done.astype(int), "Is stopped early": every.stopped_early.fillna(0).astype(int)})


def lookup(values, name):
    return pd.DataFrame({name: values, "Order": range(1, len(values) + 1)})


def trial_reasons(stopped):
    """One row per trial and reason, because a trial can have several."""
    words = stopped.post_why_stopped.fillna("(none given)").str.split().str.join(" ")
    t = pd.DataFrame({"NCT ID": stopped.nct_id, "Reason": stopped.groups.str.split("; "), "Words": words})
    return t.explode("Reason").assign(Reason=lambda x: x.Reason.map(upper_first))


def model_results(test):
    rows = []
    for i, (key, name) in enumerate(MODEL.items(), 1):
        m = test["models"][key]
        show = lambda k: f"{m[k]['value']:.3f} ({m[k]['ci'][0]:.3f} to {m[k]['ci'][1]:.3f})"
        top = m["precision_top10"]
        rows.append({"Model": name, "Order": i, "ROC-AUC": show("roc_auc"), "PR-AUC": show("pr_auc"), "Brier score": show("brier"),
                     "Top share": top["value"], "Top low": top["ci"][0], "Top high": top["ci"][1]})
    return pd.DataFrame(rows)


def india_groups(t):
    t = t.set_index("group").loc[ORDER].reset_index()
    return pd.DataFrame({
        "Site group": t.group, "Order": range(1, len(t) + 1), "Registered": t.registered, "Finished": t.trials, "Stopped": t.stopped,
        "Interval": [f"{pct(a)} to {pct(b)}" for a, b in zip(t.ci_low, t.ci_high)],
        "Share": t.share, "Low": t.ci_low, "High": t.ci_high,
        "Unknown": t.unknown_share, "Phase 3": t.phase3_share, "Industry": t.industry_share})


def facts(quality, test, reasons, india, gaps):
    """Single numbers used on the pages, already formatted."""
    best = test["models"]["boosted_trees"]
    only = india.set_index("group").loc[ORDER[0]]
    points = lambda x: f"{100 * x:+.1f}"

    def gap(group):
        g = gaps[(gaps.group == group) & (gaps.outcome == "terminated or withdrawn")].iloc[0]
        return f"{points(g.difference)} points (95% interval {points(g.ci_low)} to {points(g.ci_high)})"

    values = {
        "Riskiest 10% that stopped early": pct(best["precision_top10"]["value"]),
        "All test trials that stopped early": pct(test["test_base_rate"]),
        "Early stops found in riskiest 10%": pct(test["top10"]["share_of_all_stops"]),
        "ROC-AUC (guessing scores 0.5)": f"{best['roc_auc']['value']:.3f}",
        "Test trials": f"{test['test_trials']:,}",
        "Average predicted risk": pct(test["mean_predicted"]),
        "India-only finished": str(int(only.trials)), "India-only stopped": str(int(only.stopped)),
        "India-only unknown": pct(only.unknown_share, 0),
        "India-only gap": gap(ORDER[0]), "Multinational gap": gap(ORDER[2]),
        "Several reasons": pct(reasons["several_groups"]), "Rules match": pct(reasons["exact_match_on_200"], 0),
        "Label origin": reasons["label_origin"],
        "Downloaded": pd.Timestamp(quality["downloaded_at_utc"]).strftime("%d %B %Y").lstrip("0")}
    return pd.DataFrame({"Fact": values.keys(), "Value": values.values()})


def cohort(quality):
    unknown = quality["status_counts"]["UNKNOWN"]
    return pd.DataFrame([
        ("Registered, started 2008-2020", quality["all_statuses"]),
        ("Left out: not finished yet", quality["all_statuses"] - unknown - quality["cohort"]),
        ("Left out: status unknown", unknown),
        ("Finished, used in this report", quality["cohort"]),
        ("Of those, stopped early", quality["stopped_early"])], columns=["Step", "Count"]).assign(Order=range(1, 6))


def banned_fields(audit):
    """The "Banned" table of docs/leakage_audit.md."""
    lines = audit.split("## Banned")[1].split("\n## ")[0].strip().splitlines()[2:]
    return pd.DataFrame([[c.strip() for c in x.strip("|").split("|")] for x in lines],
                        columns=["Left out of the model", "Why"]).assign(Order=lambda x: range(1, len(x) + 1))


def main():
    read = lambda name: json.loads((REPORTS / name).read_text(encoding="utf-8"))
    quality, test = read("data_quality.json"), read("test_results.json")
    t = trials(pd.read_parquet(PROCESSED / "all_statuses.parquet"))
    stopped = pd.read_csv(PROCESSED / "stop_reasons.csv", encoding="utf-8-sig")
    india = pd.read_csv(REPORTS / "india.csv")
    cal = pd.read_csv(REPORTS / "calibration.csv")
    drivers = pd.read_csv(REPORTS / "drivers.csv").nlargest(TOP_DRIVERS, "drop_in_pr_auc")
    tables = {
        "trials": t, "phase": lookup(list(PHASE.values()), "Phase"),
        "sponsor": lookup(list(SPONSOR.values()) + [SMALL], "Sponsor"),
        "cancer_type": lookup(sorted(t["Cancer type"].unique()), "Cancer type"),
        "reason": lookup([upper_first(g) for g in GROUPS], "Reason"), "trial_reasons": trial_reasons(stopped),
        "model": model_results(test),
        "calibration": pd.DataFrame({"Risk group": range(1, len(cal) + 1), "Predicted": cal.predicted, "Actual": cal.observed,
                                     "Actual low": cal.low, "Actual high": cal.high}),
        "drivers": pd.DataFrame({"Feature": drivers.label, "Drop": drivers.drop_in_pr_auc}),
        "india": india_groups(india),
        "facts": facts(quality, test, read("stop_reasons.json"), india, pd.read_csv(REPORTS / "india_differences.csv")),
        "cohort": cohort(quality),
        "banned": banned_fields((ROOT / "docs" / "leakage_audit.md").read_text(encoding="utf-8"))}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, x in tables.items():
        if x.isna().any().any():
            raise RuntimeError(f"blank values in the Power BI table {name}")
        x.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8")
        print(name, len(x))


if __name__ == "__main__":
    main()
