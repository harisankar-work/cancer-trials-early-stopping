"""The fixed random sample of 200 stated reasons.   python -m src.reason_sample"""
import pandas as pd

from .config import PROCESSED

SEED, SIZE = 4204, 200


def stopped_trials():
    d = pd.read_parquet(PROCESSED / "cohort.parquet")
    return d[d.stopped_early == 1].reset_index(drop=True)


def draw():
    d = stopped_trials()
    return d[d.post_why_stopped.fillna("").str.strip() != ""].sample(SIZE, random_state=SEED).reset_index(drop=True)


if __name__ == "__main__":
    for i, t in enumerate(draw().post_why_stopped, 1):
        print(i, "|", " ".join(t.split()))
