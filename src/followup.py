"""Do sponsor history and competition help?   python -m src.followup choose | test | report

Follow-up written after the first model's test result (ROC-AUC 0.563) was known, so it is
reported beside that result and does not replace it. Rules fixed before looking at any score:
1. Same models, settings and years as src/train.py. Choose by ROC-AUC on 2016-2017.
2. A feature group "helps" only if it raises the best validation ROC-AUC by at least 0.01.
3. The best version with new features is scored on 2018-2020 once, whether or not it helps.
"""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from .config import PROCESSED, REPORTS
from .evaluate import boot, ci
from .features import BASE, build, split
from .history import COMPETITION, SPONSOR
from .quality_report import table
from .train import GRID, MARGIN, make_model, score

SETS = {"base": BASE, "base + sponsor history": BASE + SPONSOR, "base + competition": BASE + COMPETITION,
        "base + both": BASE + SPONSOR + COMPETITION}
CHOICE, RESULT = REPORTS / "followup_choice.json", REPORTS / "followup_test.json"


def features(d):
    h = pd.read_parquet(PROCESSED / "history.parquet").set_index("nct_id")
    return build(d).join(h.loc[d.nct_id].set_index(d.index))


def fit_predict(kind, params, cols, X, y, new):
    return make_model(kind, params, cols).fit(X[cols], y).predict_proba(new[cols])[:, 1]


def choose():
    d = pd.read_parquet(PROCESSED / "cohort.parquet")
    d = d[d.start_date < "2018-01-01"].reset_index(drop=True)      # the test years are dropped here
    X, y = features(d), d.stopped_early.astype(int)
    tr, va = split(d, "train").index, split(d, "validate").index
    rows, preds = [], {}
    for kind, grid in GRID.items():
        for name, cols in SETS.items():
            for params in grid:
                p = fit_predict(kind, params, cols, X.loc[tr], y[tr], X.loc[va])
                rows.append({"model": kind, "features": name, "params": json.dumps(params), **score(y[va], p)})
                preds[len(rows) - 1] = p
    res = pd.DataFrame(rows); res.to_csv(REPORTS / "followup_validation.csv", index=False)
    best = res.loc[res.groupby("features").roc_auc.idxmax()].set_index("features")
    where = res.groupby("features").roc_auc.idxmax()
    draws = boot(y[va], {n: preds[i] for n, i in where.items()})

    years = {}      # a second look: predict each year from the years before it
    for n, b in best.iterrows():
        years[n] = {}
        for year in range(2012, 2018):
            a, b_ = d.index[d.start_year < year], d.index[d.start_year == year]
            years[n][str(year)] = score(y[b_], fit_predict(b.model, json.loads(b.params), SETS[n], X.loc[a], y[a],
                                                           X.loc[b_]))["roc_auc"]
    new = [n for n in SETS if n != "base"]
    pick = best.roc_auc[new].idxmax()
    out = {"margin": MARGIN, "chosen": {"features": pick, "columns": SETS[pick], "model": best.model[pick],
                                        "params": json.loads(best.params[pick])},
           "validation": {n: {"model": best.model[n], "roc_auc": float(best.roc_auc[n]), "pr_auc": float(best.pr_auc[n]),
                              "roc_auc_gain": float(best.roc_auc[n] - best.roc_auc["base"]),
                              "roc_auc_gain_ci": ci(draws[n][:, 1] - draws["base"][:, 1]),
                              "helps": bool(best.roc_auc[n] - best.roc_auc["base"] >= MARGIN) if n != "base" else None,
                              "roc_auc_by_year": years[n]} for n in SETS}}
    text = json.dumps(out, indent=2)
    if RESULT.exists() and CHOICE.read_text() != text:
        raise SystemExit("The test years were already used for a different choice.")
    CHOICE.write_text(text)
    print(json.dumps(out, indent=1))


def test():
    c = json.loads(CHOICE.read_text())["chosen"]
    if RESULT.exists() and json.loads(RESULT.read_text())["chosen"] != c:
        raise SystemExit("The test years were already used for a different choice.")
    first = json.loads((REPORTS / "model_choice.json").read_text())
    old = first["models"][first["chosen"]]
    d = pd.read_parquet(PROCESSED / "cohort.parquet")
    X, y = features(d), d.stopped_early.astype(int)
    tr, te = split(d, "train").index, split(d, "test").index
    preds = {"first model": fit_predict(first["chosen"], old["params"], old["columns"], X.loc[tr], y[tr], X.loc[te]),
             "with new features": fit_predict(c["model"], c["params"], c["columns"], X.loc[tr], y[tr], X.loc[te])}
    draws, keys = boot(y[te], preds), ["pr_auc", "roc_auc", "brier", "precision_top10"]
    s = {n: score(y[te], p) for n, p in preds.items()}
    out = {"chosen": c, "test_trials": len(te), "base_rate": float(y[te].mean()),
           "models": {n: {k: {"value": float(s[n][k]), "ci": ci(draws[n][:, i])} for i, k in enumerate(keys)} for n in s},
           "gain": {k: {"value": float(s["with new features"][k] - s["first model"][k]),
                        "ci": ci(draws["with new features"][:, i] - draws["first model"][:, i])}
                    for i, k in enumerate(keys)},
           "mean_predicted": float(np.mean(preds["with new features"]))}
    RESULT.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


def report():
    """Write the result up, with a look at how the new features changed over time. Nothing is refitted."""
    c, r = json.loads(CHOICE.read_text()), json.loads(RESULT.read_text())
    d = pd.read_parquet(PROCESSED / "cohort.parquet")
    X, rows = features(d), []
    for f in SPONSOR + COMPETITION:
        row = {"feature": f}
        for name in ("train", "validate", "test"):
            i = split(d, name).index
            row[f"{name}_median"] = float(X.loc[i, f].median())
            row[f"{name}_auc"] = float(roc_auc_score(d.stopped_early[i].astype(int), X.loc[i, f]))
        rows.append(row)
    shift = pd.DataFrame(rows); shift.to_csv(REPORTS / "followup_shift.csv", index=False)
    span = lambda x: f"{x['value']:.3f} ({x['ci'][0]:.3f} to {x['ci'][1]:.3f})"
    old, new, gain = r["models"]["first model"], r["models"]["with new features"], r["gain"]
    lo, hi = gain["roc_auc"]["ci"]
    verdict = ("improved the model" if lo > 0 else "made the model worse" if hi < 0 else
               "did not reliably change the model, and the score was " + ("higher" if gain["roc_auc"]["value"] > 0 else "lower"))
    md = f"""# Follow-up: sponsor history and competition

Generated by `src/followup.py`. Done after the first test result was known, so it sits beside that result and does not replace it.

**Result: the new features {verdict}.** ROC-AUC on the {r['test_trials']:,} test trials went from {old['roc_auc']['value']:.3f} to {new['roc_auc']['value']:.3f}. The first model stays.

## What was added

- **Sponsor history:** earlier trials by the same sponsor, how many had ended, and whether more or fewer of them stopped than average at that time.
- **Competition:** trials of the same cancer type registered in the two years before, how many had not ended, and how many of those belong to the same sponsor.

Each value uses only what was known on the day a trial was registered. Tests delete the future and confirm nothing changes.

## Choosing, on 2016-2017

{table(['Features', 'ROC-AUC', 'Gain', '95% interval of gain'], [(n, f"{v['roc_auc']:.3f}", '-' if n == 'base' else f"{v['roc_auc_gain']:+.3f}", '-' if n == 'base' else f"{v['roc_auc_gain_ci'][0]:+.3f} to {v['roc_auc_gain_ci'][1]:+.3f}") for n, v in c['validation'].items()])}

## Scored once, on 2018-2020

{table(['Measure', 'First model', 'With new features', 'Change'], [(n, span(old[k]), span(new[k]), f"{gain[k]['value']:+.3f} ({gain[k]['ci'][0]:+.3f} to {gain[k]['ci'][1]:+.3f})") for n, k in (('ROC-AUC', 'roc_auc'), ('PR-AUC', 'pr_auc'), ('Brier score, lower is better', 'brier'), ('Stopped among riskiest 10%', 'precision_top10'))])}

## How the features changed over time

ROC-AUC of each feature alone: 0.5 is no signal, and crossing 0.5 means its direction flipped. Medians are on a log scale, except the stop gap.

{table(['Feature', 'Median 2008-15', '2016-17', '2018-20', 'ROC-AUC 2008-15', '2016-17', '2018-20'], [(x.feature, *(f'{v:.2f}' for v in (x.train_median, x.validate_median, x.test_median)), *(f'{v:.3f}' for v in (x.train_auc, x.validate_auc, x.test_auc))) for x in shift.itertuples()])}

## Limits

- The download starts with trials that began in 2008, so sponsor history is short in the early years and grows later.
- It covers Phase 2-3 cancer trials only, so a sponsor's other trials are not counted.
- Sponsor names are the current ones. Mergers and renames are not traced.
- Trials with an unknown status count as open.
"""
    (REPORTS / "followup.md").write_text(md, encoding="utf-8"); print(md)


if __name__ == "__main__":
    {"choose": choose, "test": test, "report": report}[sys.argv[1]]()
