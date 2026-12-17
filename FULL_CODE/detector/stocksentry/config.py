"""Central constants and paths. Everything tunable lives here."""
from __future__ import annotations

import os
from pathlib import Path

DETECTOR_DIR = Path(__file__).resolve().parents[1]       # FULL_CODE/detector
FULL_CODE = DETECTOR_DIR.parent                           # FULL_CODE
PROJECT_ROOT = FULL_CODE.parent
DATA_DIR = Path(os.environ.get("STOCKSENTRY_DATA", FULL_CODE / "data"))
ARTIFACT_DIR = DETECTOR_DIR / "artifacts"
SUBMISSION_DIR = PROJECT_ROOT / "submission"

DEV_WINDOW = ("2026-06-04", "2026-09-02")
TEST_WINDOW = ("2026-09-03", "2026-09-30")
K = 20  # manager's daily verification budget per store

POSITIVE_TYPES = ("phantom", "misplaced")
LABEL_CODES = {"phantom": 1, "misplaced": 2, "delisted": 3}
CODE_LABELS = {v: k for k, v in LABEL_CODES.items()}

SEED = 7
