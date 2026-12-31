"""Draw the fixed random sample of 50 trials for the relevance review.
    python -m src.relevance_sample     prints the sample; labels are kept in
                                       reports/relevance_review.csv
"""
import pandas as pd

from .clean import load_raw
from .config import PROCESSED

SEED, SIZE = 20261231, 50


def draw():
    return pd.read_parquet(PROCESSED / "cohort.parquet").sample(SIZE, random_state=SEED)


if __name__ == "__main__":
    text_of = {s["protocolSection"]["identificationModule"]["nctId"]:
               s["protocolSection"].get("eligibilityModule", {}).get("eligibilityCriteria", "") for s in load_raw()}
    for i, r in enumerate(draw().itertuples(), 1):
        text = " ".join(text_of[r.nct_id].split())[:330]
        print(f"{i}. {r.nct_id} | {r.title} | COND: {r.conditions[:150]} | "
              f"{r.primary_purpose} | MeSH={r.mesh_neoplasm}\n   {text}")
