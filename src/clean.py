"""Flatten cached JSON to one row per trial.   python -m src.clean

Columns starting with `post_` can reveal the outcome, or may have been edited
later. They are kept for reporting only and must never become model features.
"""
import gzip
import json
import re

import pandas as pd

from .config import (FIRST_YEAR, LAST_YEAR, MODEL_STATUSES, PROCESSED, RAW,
                     STOPPED)

_BULLET = re.compile(r"^\s*(?:[*•-]|\d+[.)])\s*\S", re.M)
# Stated reasons that name a person without "Dr". Found by reading every unusual capitalised word.
NAMED = {"NCT03150836": r"(?<=Co-PI )\w+ \w+", "NCT03856112": r"(?<=CTEP, )\w+ \w+"}


def parse_date(text):
    """Return (timestamp, precision). `2015-03` becomes 1 March, 'month'."""
    if not text:
        return pd.NaT, None
    precision = {4: "year", 7: "month", 10: "day"}.get(len(text))
    if precision is None:
        raise ValueError(f"unexpected date: {text!r}")
    padded = text + {"year": "-01-01", "month": "-01", "day": ""}[precision]
    return pd.to_datetime(padded, format="%Y-%m-%d"), precision


def target(status):
    """1 = stopped early, 0 = completed, None = not used for modelling."""
    if status in STOPPED:
        return 1
    return 0 if status == "COMPLETED" else None


def registered_after_start(submitted, start, precision):
    """True only when certain. With a month-only start date, a registration in
    that same month counts as not late, because the order is unknown."""
    if pd.isna(submitted) or pd.isna(start):
        return None
    if precision == "day":
        return bool(submitted > start)
    unit = "M" if precision == "month" else "Y"
    return bool(submitted.to_period(unit) > start.to_period(unit))


def age_years(text):
    """'18 Years' -> 18.0, '6 Months' -> 0.5"""
    if not text:
        return None
    number, unit = text.split()
    per_year = {"year": 1, "month": 12, "week": 52.18, "day": 365.25,
                "hour": 8766, "minute": 525960}
    return float(number) / per_year[unit.lower().rstrip("s")]


def flatten(study):
    p = study["protocolSection"]
    status = p["statusModule"]
    sponsor = p.get("sponsorCollaboratorsModule", {})
    design = p.get("designModule", {})
    info = design.get("designInfo", {})
    enrol = design.get("enrollmentInfo", {})
    cond = p.get("conditionsModule", {})
    arms = p.get("armsInterventionsModule", {})
    elig = p.get("eligibilityModule", {})
    sites = p.get("contactsLocationsModule", {}).get("locations", [])
    mesh = study.get("derivedSection", {}).get("conditionBrowseModule", {})
    mesh_ids = {m["id"] for k in ("meshes", "ancestors") for m in mesh.get(k, [])}

    start, precision = parse_date(status.get("startDateStruct", {}).get("date"))
    submitted, _ = parse_date(status.get("studyFirstSubmitDate"))
    return {
        "nct_id": p["identificationModule"]["nctId"],
        "title": p["identificationModule"].get("briefTitle"),
        "stopped_early": target(status["overallStatus"]),
        "start_date": start,
        "post_start_precision": precision,
        "start_year": start.year if pd.notna(start) else None,
        "first_submitted": submitted,
        "registered_after_start": registered_after_start(submitted, start, precision),
        "phase": "/".join(design.get("phases", [])) or None,
        "study_type": design.get("studyType"),
        "sponsor_class": sponsor.get("leadSponsor", {}).get("class"),
        "has_collaborators": bool(sponsor.get("collaborators")),
        "conditions": "|".join(cond.get("conditions", [])) or None,
        "keywords": "|".join(cond.get("keywords", [])) or None,
        "mesh_conditions": "|".join(m["term"] for m in mesh.get("meshes", [])) or None,
        "mesh_neoplasm": "D009369" in mesh_ids,
        "intervention_types": "|".join(sorted({i["type"] for i in arms.get("interventions", [])
                                               if i.get("type")})) or None,
        "n_arms": len(arms.get("armGroups", [])) or None,
        "allocation": info.get("allocation"),
        "intervention_model": info.get("interventionModel"),
        "masking": info.get("maskingInfo", {}).get("masking"),
        "primary_purpose": info.get("primaryPurpose"),
        "n_criteria": count_criteria(elig.get("eligibilityCriteria")),
        "eligibility_length": len(elig.get("eligibilityCriteria") or ""),
        "min_age_years": age_years(elig.get("minimumAge")),
        "max_age_years": age_years(elig.get("maximumAge")),
        "sex": elig.get("sex"),
        "post_status": status["overallStatus"],
        "post_why_stopped": hide_names(status.get("whyStopped"), p["identificationModule"]["nctId"]),
        "post_enrollment": enrol.get("count"),
        "post_enrollment_type": enrol.get("type"),
        "post_n_sites": len(sites),
        "post_countries": "|".join(sorted({s["country"] for s in sites if s.get("country")})) or None,
    }


def count_criteria(text):
    """Bulleted or numbered lines; if there are none, non-empty lines."""
    text = text or ""
    return len(_BULLET.findall(text)) or sum(bool(x.strip()) for x in text.splitlines())


def hide_names(text, nct_id):
    """Take people's names out of the stated reason. They are public, but not needed here.
    The wording must not trigger a rule in src/reasons.py: "removed" did, through "moved"."""
    if text:
        text = re.sub(r"(\bDr\.? )[A-Z]\w+", r"\1[name hidden]", text)
        if nct_id in NAMED:
            text = re.sub(NAMED[nct_id], "[name hidden]", text)
    return text


def load_raw():
    for path in sorted(RAW.glob("*.json.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            yield from json.load(f)


def select_cohort(df):
    """Trials used for modelling: in the date window, with a final status."""
    return df[df.start_year.between(FIRST_YEAR, LAST_YEAR)
              & df.post_status.isin(MODEL_STATUSES)].reset_index(drop=True)


def main():
    manifest = json.loads((RAW / "manifest.json").read_text())
    df = pd.DataFrame(flatten(s) for s in load_raw())
    if len(df) != manifest["total"]:
        raise RuntimeError(f"{len(df)} rows, expected {manifest['total']}")
    raw_duplicates = int(df.nct_id.duplicated().sum())
    df = df.drop_duplicates("nct_id").sort_values("nct_id", ignore_index=True)
    df["stopped_early"] = df["stopped_early"].astype("Int8")
    df["start_year"] = df["start_year"].astype("Int16")
    df["registered_after_start"] = df["registered_after_start"].astype("boolean")
    cohort = select_cohort(df)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PROCESSED / "all_statuses.parquet", index=False)
    cohort.to_parquet(PROCESSED / "cohort.parquet", index=False)
    (PROCESSED / "clean_log.json").write_text(json.dumps(
        {"download": manifest, "raw_rows": manifest["total"], "duplicate_rows_removed": raw_duplicates,
         "all_statuses": len(df), "cohort": len(cohort)}, indent=2))
    print(f"{len(df)} trials, {len(cohort)} in the modelling cohort")


if __name__ == "__main__":
    main()
