"""Save the drafted relevance labels.   python -m src.write_review

Labels were drafted by Claude (AI) from the title, conditions and start of the
entry criteria. They are not human-reviewed. Refuses to overwrite the CSV, so
that your corrections are never lost.
"""
from .config import REPORTS
from .relevance_sample import draw

NOT_CANCER = {
    "NCT00704912": ("unrelated", "Polycystic ovary syndrome; MeSH files it under cysts, a branch of neoplasms"),
    "NCT02911857": ("unrelated", "Periodic fever syndrome; no visible reason for the match"),
    "NCT02739555": ("benign", "Osteoid osteoma, a benign bone tumour"),
    "NCT01419639": ("benign", "Neurofibromatosis type 2, mostly benign tumours; borderline call"),
}
RELATED = {
    "NCT02710422": "Recovery after prostate cancer surgery",
    "NCT01418742": "Skin side effects of a colorectal cancer drug",
    "NCT03060070": "Pain relief in cancer surgery",
    "NCT03294330": "Imaging of lymph nodes in melanoma or breast cancer",
    "NCT03070574": "Prevention of colorectal cancer in high-risk people",
}

if __name__ == "__main__":
    path = REPORTS / "relevance_review.csv"
    if path.exists():
        raise SystemExit(f"{path} exists; delete it first to start again")
    s = draw()[["nct_id", "title", "conditions", "mesh_neoplasm"]].copy()
    s["draft_label"] = [NOT_CANCER[i][0] if i in NOT_CANCER else
                        "cancer_supportive_or_prevention" if i in RELATED else
                        "cancer_treatment" for i in s.nct_id]
    s["draft_note"] = [NOT_CANCER[i][1] if i in NOT_CANCER else RELATED.get(i, "")
                       for i in s.nct_id]
    s["your_label"] = ""
    s.to_csv(path, index=False, encoding="utf-8-sig")
