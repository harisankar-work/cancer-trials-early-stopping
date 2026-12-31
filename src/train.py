"""Compare models using 2008-2017 data only.   python -m src.train

Fits on 2008-2015 and scores on 2016-2017, then writes the final choice to
reports/model_choice.json. It never loads the test years.

Rules fixed before looking at any score:
1. Within each model type, take the settings with the best validation PR-AUC.
2. Start year and "registered after start" are left out unless adding one
   raises PR-AUC by at least 0.01, since both carry a known risk.
3. Prefer logistic regression unless boosted trees win by at least 0.01.
"""
import json

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from .config import PROCESSED, REPORTS
from .features import BASE, CATEGORICAL, NUMERIC, OPTIONAL, build, split

MARGIN = 0.01
SKEWED = ["n_arms", "n_criteria", "eligibility_length"]
GRID = {"logistic": [{"alpha": a} for a in (300, 100, 30, 10, 3, 1)],
        "boosted_trees": [{"learning_rate": 0.04, "max_iter": n, "max_leaf_nodes": m,
                           "min_samples_leaf": 60, "l2_regularization": 5.0}
                          for n in (75, 150, 300) for m in (4, 8, 16)]}


def make_model(kind, params, columns):
    """Missing values take the most common or middle training value, and no
    'was missing' flag is added, because blanks can hint at the outcome."""
    cats = [c for c in columns if c in CATEGORICAL]
    skewed = [c for c in columns if c in SKEWED]
    rest = [c for c in columns if c not in cats + skewed]
    prep = ColumnTransformer([
        ("cat", make_pipeline(SimpleImputer(missing_values=None, strategy="most_frequent"),
                              OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=30,
                                            sparse_output=False)), cats),
        ("skew", make_pipeline(SimpleImputer(strategy="median"),
                               FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
                               StandardScaler()), skewed),
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), rest)])
    clf = (LogisticRegression(max_iter=3000, **params) if kind == "logistic"
           else HistGradientBoostingClassifier(random_state=0, early_stopping=False, **params))
    return make_pipeline(prep, clf)


def score(y, p):
    y, p = np.asarray(y, int), np.asarray(p, float)
    top = np.argsort(-p, kind="stable")[:max(1, round(len(p) * 0.1))]
    return {"pr_auc": average_precision_score(y, p), "roc_auc": roc_auc_score(y, p),
            "brier": brier_score_loss(y, p), "precision_top10": y[top].mean()}


def main():
    d = pd.read_parquet(PROCESSED / "cohort.parquet")
    tr, va = split(d, "train"), split(d, "validate")
    del d
    Xt, Xv = build(tr), build(va)
    yt, yv = tr.stopped_early.astype(int), va.stopped_early.astype(int)
    sets = {"base": BASE, "base + start year": BASE + ["start_year"],
            "base + registered after start": BASE + ["registered_after_start"],
            "base + both": BASE + OPTIONAL}
    rows = [{"model": "average", "features": "none", "params": "{}",
             **score(yv, np.full(len(yv), yt.mean())), "precision_top10": yv.mean()}]
    for kind, grid in GRID.items():
        for name, cols in sets.items():
            for params in grid:
                p = make_model(kind, params, cols).fit(Xt[cols], yt).predict_proba(Xv[cols])[:, 1]
                rows.append({"model": kind, "features": name, "params": json.dumps(params), **score(yv, p)})
    res = pd.DataFrame(rows)
    res.to_csv(REPORTS / "validation_results.csv", index=False)

    best = res[res.model != "average"].sort_values("pr_auc", ascending=False).groupby(["model", "features"]).head(1)
    base = best[best.features == "base"].set_index("model")
    choice = {"margin": MARGIN, "models": {}, "feature_gain_pr_auc": {}}
    for kind in GRID:
        b = best[best.model == kind].set_index("features")
        gains = {f: float(b.pr_auc[f] - b.pr_auc["base"]) for f in sets if f != "base"}
        choice["feature_gain_pr_auc"][kind] = gains
        extra = [c for f, c in (("base + start year", "start_year"),
                                ("base + registered after start", "registered_after_start"))
                 if gains[f] >= MARGIN]
        name = {0: "base", 2: "base + both"}.get(len(extra)) or (
            "base + start year" if extra == ["start_year"] else "base + registered after start")
        choice["models"][kind] = {"features": name, "columns": sets[name],
                                  "params": json.loads(b.params[name]), "validation_pr_auc": float(b.pr_auc[name])}
    m = choice["models"]
    gap = m["boosted_trees"]["validation_pr_auc"] - m["logistic"]["validation_pr_auc"]
    choice["chosen"] = "boosted_trees" if gap >= MARGIN else "logistic"
    choice["train_trials"], choice["validation_trials"] = len(tr), len(va)
    choice["train_base_rate"], choice["validation_base_rate"] = float(yt.mean()), float(yv.mean())
    (REPORTS / "model_choice.json").write_text(json.dumps(choice, indent=2))
    pd.set_option("display.width", 200, "display.max_colwidth", 90)
    print(res.iloc[[0]].round(4).to_string()); print(best.round(4).to_string())
    print("chosen:", choice["chosen"], {k: v["features"] for k, v in m.items()})


if __name__ == "__main__":
    main()
