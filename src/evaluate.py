"""Score the locked model on 2018-2020.   python -m src.evaluate

Reads reports/model_choice.json. Once test results exist, it refuses to score a
different choice, so the test years cannot be used to pick a model.
"""
import hashlib
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter
from sklearn.inspection import permutation_importance

from .config import PROCESSED, REPORTS
from .explore import AXIS, BLUE, FIG, GRID, MUTED, PHASE, SMALL, SPONSOR
from .features import CATEGORICAL, build, split
from .quality_report import NON_CANCER_SCREEN, pct, table, wilson
from .train import make_model, score

COVID = r"covid|corona|pandemic|sars-cov"
NAMES = {"average": "Always predict the average", "logistic": "Logistic regression", "boosted_trees": "Boosted trees"}
METRICS = ["pr_auc", "roc_auc", "brier", "precision_top10"]
LABELS = {"eligibility_length": "Length of entry criteria", "n_criteria": "Number of entry criteria",
          "n_arms": "Number of arms", "primary_purpose": "Primary purpose", "cancer_type": "Cancer type",
          "phase": "Phase", "sponsor_class": "Sponsor class", "has_collaborators": "Has collaborators",
          "intervention_model": "Intervention model", "masking": "Masking", "allocation": "Allocation",
          "min_age": "Minimum age", "max_age": "Maximum age", "has_max_age": "Has a maximum age", "sex": "Sex",
          "n_intervention_types": "Number of intervention types"}


def boot(y, preds, n=1000, seed=0):
    """Resample trials with replacement. Every model sees the same resamples,
    so differences between models can be compared fairly."""
    rng, y = np.random.default_rng(seed), np.asarray(y, int)
    draws = {m: [] for m in preds}
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        for m, p in preds.items():
            s = score(y[i], p[i])
            if m == "average":
                s["precision_top10"] = y[i].mean()
            draws[m].append([s[k] for k in METRICS])
    return {m: np.array(v) for m, v in draws.items()}


def ci(a):
    return [float(x) for x in np.percentile(a, [2.5, 97.5])]


def subset(y, p, mask):
    y, p = np.asarray(y)[mask], p[mask]
    out = {"trials": int(len(y)), "base_rate": float(y.mean()), "mean_predicted": float(p.mean())}
    if len(y) >= 100 and 20 <= y.sum() <= len(y) - 20:
        b = boot(y, {"m": p}, 500)["m"]
        out.update(score(y, p)); out["roc_auc_ci"], out["pr_auc_ci"] = ci(b[:, 1]), ci(b[:, 0])
    return {k: float(v) if isinstance(v, np.floating) else v for k, v in out.items()}


def drivers(model, X, y):
    r = permutation_importance(model, X, y, scoring="average_precision", n_repeats=15, random_state=0)
    out = []
    for i, c in enumerate(X):
        if c in CATEGORICAL:
            vals = [v for v, n in X[c].value_counts().items() if n >= 50]
        else:
            vals = sorted(set(X[c].quantile([.1, .9])))
        avg = {str(v): float(model.predict_proba(X.assign(**{c: v}))[:, 1].mean()) for v in vals}
        out.append({"feature": c, "label": LABELS.get(c, c.replace("uses_", "Uses ")),
                    "drop_in_pr_auc": float(r.importances_mean[i]), "sd": float(r.importances_std[i]),
                    "lowest_risk_value": min(avg, key=avg.get), "lowest_risk": min(avg.values()),
                    "highest_risk_value": max(avg, key=avg.get), "highest_risk": max(avg.values())})
    return pd.DataFrame(out).sort_values("drop_in_pr_auc", ascending=False)


def style(ax, axis):
    ax.grid(axis=axis, color=GRID, lw=.8); ax.set_axisbelow(True); ax.tick_params(length=0)


def calibration(y, p):
    bins = pd.qcut(pd.Series(p).rank(method="first"), 10, labels=False)
    t = pd.DataFrame({"b": bins, "p": p, "y": np.asarray(y)}).groupby("b").agg(
        predicted=("p", "mean"), observed=("y", "mean"), stopped=("y", "sum"), trials=("y", "size"))
    t["low"], t["high"] = zip(*(wilson(k, n) for k, n in zip(t.stopped, t.trials)))
    fig, ax = plt.subplots(figsize=(6, 5.4), layout="constrained")
    ax.plot([0, .75], [0, .75], color=AXIS, lw=1); ax.text(.655, .625, "perfect", color=MUTED, fontsize=9)
    ax.vlines(t.predicted, t.low, t.high, color=BLUE, lw=2, alpha=.45)
    ax.plot(t.predicted, t.observed, "o", color=BLUE, ms=8, mec="white", mew=1.5)
    ax.set_xlim(0, .75); ax.set_ylim(0, .75); style(ax, "both")
    ax.xaxis.set_major_formatter(PercentFormatter(1, 0)); ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.set_xlabel("Predicted risk, trials in ten equal groups", color=MUTED)
    ax.set_ylabel("Actually stopped early (95% interval)", color=MUTED)
    fig.suptitle("Predicted against actual, 2018-2020", x=.01, ha="left", fontsize=12, fontweight="bold")
    fig.savefig(FIG / "calibration.png", dpi=160); plt.close(fig)
    t.reset_index(drop=True).to_csv(REPORTS / "calibration.csv", index=False)


def driver_chart(t):
    t = t.head(10)[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")
    ax.barh(t.label, t.drop_in_pr_auc, color=BLUE, height=.55)
    ax.hlines(t.label, t.drop_in_pr_auc - t.sd, t.drop_in_pr_auc + t.sd, color=MUTED, lw=1)
    style(ax, "x"); ax.spines["left"].set_visible(False)
    ax.set_xlabel("Drop in PR-AUC when the feature is shuffled, 2016-2017. Thin line: one standard deviation.",
                  color=MUTED, fontsize=9)
    fig.suptitle("What the model relies on most", x=.01, ha="left", fontsize=12, fontweight="bold")
    fig.savefig(FIG / "drivers.png", dpi=160); plt.close(fig)


def main():
    text = (REPORTS / "model_choice.json").read_text()
    choice, key = json.loads(text), hashlib.sha256(
        json.dumps({k: v for k, v in json.loads(text).items() if k in ("chosen", "models")},
                   sort_keys=True).encode()).hexdigest()[:16]
    result_path = REPORTS / "test_results.json"
    if result_path.exists() and json.loads(result_path.read_text())["choice_id"] != key:
        raise SystemExit("The test years were already used for a different model choice.")

    d = pd.read_parquet(PROCESSED / "cohort.parquet")
    tr, va, te = (split(d, s) for s in ("train", "validate", "test"))
    te = te.reset_index(drop=True)
    X = {n: build(x) for n, x in (("tr", tr), ("va", va), ("te", te))}
    y = {n: x.stopped_early.astype(int) for n, x in (("tr", tr), ("va", va), ("te", te))}
    yt = y["te"].to_numpy()

    models, preds = {}, {"average": np.full(len(te), y["tr"].mean())}
    for kind, m in choice["models"].items():
        models[kind] = make_model(kind, m["params"], m["columns"]).fit(X["tr"][m["columns"]], y["tr"])
        preds[kind] = models[kind].predict_proba(X["te"][m["columns"]])[:, 1]
    best = choice["chosen"]; p = preds[best]; spec = choice["models"][best]; cols = spec["columns"]

    draws = boot(yt, preds)
    main_rows = {}
    for m, q in preds.items():
        s = score(yt, q)
        if m == "average":
            s["precision_top10"] = yt.mean()
        main_rows[m] = {k: {"value": float(s[k]), "ci": ci(draws[m][:, i])} for i, k in enumerate(METRICS)}
    top = np.argsort(-p, kind="stable")[:round(len(p) * .1)]
    diff = lambda a, b, i: ci(draws[a][:, i] - draws[b][:, i])
    other = "logistic" if best == "boosted_trees" else "boosted_trees"

    covid = te.post_why_stopped.fillna("").str.lower().str.contains(COVID).to_numpy()
    words = (te.title.fillna("") + " " + te.conditions.fillna("") + " " + te.keywords.fillna("")).str.lower()
    cancer = words.str.contains(NON_CANCER_SCREEN).to_numpy()
    kept = tr.post_status.ne("WITHDRAWN").to_numpy()
    term_model = make_model(best, spec["params"], cols).fit(X["tr"][cols][kept], y["tr"][kept])
    term_mask = te.post_status.ne("WITHDRAWN").to_numpy()
    checks = {"All test trials": subset(yt, p, np.ones(len(te), bool)),
              "Without COVID-related stops": subset(yt, p, ~covid),
              "Terminated only (refitted, no withdrawn)":
                  subset(yt, term_model.predict_proba(X["te"][cols])[:, 1], term_mask),
              "Without likely non-cancer trials": subset(yt, p, cancer)}
    groups = {"Sponsor class": te.sponsor_class.map(SPONSOR).fillna(SMALL), "Phase": te.phase.map(PHASE),
              "Start year": te.start_year.astype(str)}
    sub = [{"breakdown": b, "group": g, **subset(yt, p, (s == g).to_numpy())}
           for b, s in groups.items() for g in sorted(s.unique())]

    drv = drivers(models[best], X["va"][cols], y["va"])
    drv.to_csv(REPORTS / "drivers.csv", index=False)
    FIG.mkdir(parents=True, exist_ok=True)
    calibration(yt, p); driver_chart(drv)
    pd.DataFrame({"nct_id": te.nct_id, "start_year": te.start_year, "stopped_early": yt,
                  "predicted_risk": p.round(4)}).to_csv(REPORTS / "test_predictions.csv", index=False)
    pd.DataFrame(sub).to_csv(REPORTS / "test_subgroups.csv", index=False)

    result = {"choice_id": key, "chosen": best, "test_trials": len(te), "test_base_rate": float(yt.mean()),
              "train_base_rate": float(y["tr"].mean()), "mean_predicted": float(p.mean()), "models": main_rows,
              "top10": {"trials": len(top), "stopped": int(yt[top].sum()),
                        "share_of_all_stops": float(yt[top].sum() / yt.sum())},
              "differences": {"pr_auc_minus_base_rate": diff(best, "average", 0),
                              "brier_minus_average": diff(best, "average", 2),
                              f"pr_auc_{best}_minus_{other}": diff(best, other, 0),
                              f"roc_auc_{best}_minus_{other}": diff(best, other, 1)},
              "covid_stops": int((covid & (yt == 1)).sum()), "checks": checks}
    result_path.write_text(json.dumps(result, indent=2))
    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(json.dumps(result, indent=1)); print(pd.DataFrame(sub).round(3).to_string()); print(drv.round(4).to_string())


if __name__ == "__main__":
    main()
