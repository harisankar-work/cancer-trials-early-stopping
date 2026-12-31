"""Save draft labels for the 200 sampled reasons.   python -m src.write_reason_labels

Drafted by Claude (AI) from the reason text alone, before any keyword rule was
written. Not human-labelled. Refuses to overwrite the CSV, so your corrections
are never lost.
"""
from .config import REPORTS
from .reason_sample import draw

CODES = {"rec": "slow recruitment", "fund": "funding", "biz": "sponsor or business decision", "safe": "safety",
         "eff": "lack of effect", "pos": "positive result", "drug": "drug supply",
         "site": "investigator or site issue", "cov": "COVID-19", "oth": "other", "ns": "not stated"}
# Every number not listed here is "rec" (slow recruitment) alone.
DRAFT = {
    1: "oth", 2: "safe", 3: "oth", 4: "biz", 6: "eff", 8: "eff", 9: "eff", 10: "biz", 11: "biz", 14: "biz",
    16: "fund", 17: "biz", 18: "oth", 20: "fund", 21: "oth", 24: "safe", 25: "biz", 26: "oth", 27: "biz",
    28: "biz", 29: "pos", 30: "oth", 31: "safe eff", 32: "oth", 33: "biz", 35: "fund biz", 37: "fund",
    38: "biz", 40: "rec eff safe", 41: "eff", 43: "rec biz", 44: "site", 46: "site", 47: "oth", 49: "fund",
    51: "eff", 52: "biz", 54: "biz", 56: "oth", 57: "oth", 58: "site", 59: "oth", 60: "biz", 61: "oth",
    62: "oth", 63: "safe", 64: "eff", 65: "oth", 67: "eff", 68: "site", 69: "oth", 70: "biz", 71: "ns",
    72: "rec safe", 74: "biz", 75: "drug", 76: "fund", 77: "site", 78: "oth", 80: "oth", 82: "fund",
    83: "fund", 84: "eff", 86: "biz", 88: "site", 93: "oth", 94: "eff", 96: "drug", 97: "biz", 98: "eff",
    100: "oth", 103: "drug fund", 104: "eff", 108: "drug", 110: "fund", 111: "safe", 113: "fund",
    114: "biz eff", 115: "rec cov", 118: "biz", 119: "eff", 120: "oth", 121: "ns", 126: "fund", 129: "eff",
    132: "oth", 136: "drug", 138: "fund", 139: "safe", 140: "biz", 142: "biz", 145: "biz", 146: "oth",
    147: "site", 148: "rec pos site", 149: "rec oth", 151: "safe", 152: "oth", 153: "eff", 154: "site",
    155: "eff", 160: "safe", 161: "eff", 164: "biz", 165: "fund eff", 166: "biz oth", 168: "oth",
    169: "site", 170: "eff", 171: "site", 174: "biz", 177: "oth", 178: "fund", 187: "drug", 188: "eff",
    189: "fund", 191: "safe", 192: "safe", 193: "oth", 194: "biz", 195: "oth", 199: "biz"}

if __name__ == "__main__":
    path = REPORTS / "reason_labels.csv"
    if path.exists():
        raise SystemExit(f"{path} exists; delete it first to start again")
    s = draw()[["nct_id", "post_why_stopped"]].rename(columns={"post_why_stopped": "reason"})
    s.insert(0, "number", range(1, len(s) + 1))
    s["draft_labels"] = ["; ".join(CODES[c] for c in DRAFT.get(i, "rec").split()) for i in s.number]
    s["your_labels"] = ""
    s.to_csv(path, index=False, encoding="utf-8-sig")
