"""Cohort definition and paths, shared by every step."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"

FIRST_YEAR, LAST_YEAR = 2008, 2020
STOPPED = ("TERMINATED", "WITHDRAWN")
MODEL_STATUSES = ("COMPLETED",) + STOPPED

CONDITION = "cancer"
INTERVENTIONAL = "AREA[StudyType]INTERVENTIONAL"
PHASE_2_3 = f"{INTERVENTIONAL} AND (AREA[Phase]PHASE2 OR AREA[Phase]PHASE3)"
