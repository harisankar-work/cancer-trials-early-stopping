"""Turn the cohort into model features.

Only columns named in SOURCES are ever read, so a banned `post_` column cannot
slip in. docs/leakage_audit.md explains each decision.
"""
import pandas as pd

from .cancer_type import cancer_type

SOURCES = ["title", "conditions", "phase", "sponsor_class", "has_collaborators", "intervention_types",
           "n_arms", "allocation", "intervention_model", "masking", "primary_purpose",
           "n_criteria", "eligibility_length", "min_age_years", "max_age_years", "sex", "start_year",
           "registered_after_start"]
CATEGORICAL = ["phase", "sponsor_class", "cancer_type", "allocation", "intervention_model",
               "masking", "primary_purpose", "sex"]
INTERVENTIONS = ["DRUG", "BIOLOGICAL", "RADIATION", "PROCEDURE", "DEVICE", "BEHAVIORAL"]
NUMERIC = ["has_collaborators", "n_arms", "n_intervention_types", "n_criteria",
           "eligibility_length", "min_age", "has_max_age", "max_age"] + \
          [f"uses_{i.lower()}" for i in INTERVENTIONS]
BASE = CATEGORICAL + NUMERIC
OPTIONAL = ["start_year", "registered_after_start"]  # tested with and without

SPLITS = {"train": ("2008-01-01", "2015-12-31"),
          "validate": ("2016-01-01", "2017-12-31"),
          "test": ("2018-01-01", "2020-12-31")}


def build(df):
    s = df[SOURCES]
    out = s[["phase", "sponsor_class", "allocation", "intervention_model", "masking",
             "primary_purpose", "sex"]].astype(object)
    out = out.where(out.notna(), None)
    out["cancer_type"] = [cancer_type(t, c) for t, c in zip(s.title, s.conditions)]
    out["has_collaborators"] = s.has_collaborators.astype(float)
    out["n_arms"] = s.n_arms.astype(float)
    types = s.intervention_types.fillna("").str.split("|")
    out["n_intervention_types"] = types.map(len).astype(float)
    for i in INTERVENTIONS:
        out[f"uses_{i.lower()}"] = types.map(lambda x, i=i: float(i in x))
    out["n_criteria"] = s.n_criteria.astype(float)
    out["eligibility_length"] = s.eligibility_length.astype(float)
    # A blank age limit means "no limit", so it is a real value and not missing.
    out["min_age"] = s.min_age_years.fillna(0).astype(float)
    out["has_max_age"] = s.max_age_years.notna().astype(float)
    out["max_age"] = s.max_age_years.fillna(100).clip(upper=100).astype(float)
    out["start_year"] = s.start_year.astype(float)
    out["registered_after_start"] = s.registered_after_start.astype(float)
    out = out[BASE + OPTIONAL]
    if any(c.startswith("post_") for c in out):
        raise RuntimeError("banned column in the feature table")
    return out


def split(df, name):
    lo, hi = SPLITS[name]
    return df[df.start_date.between(lo, hi)]
