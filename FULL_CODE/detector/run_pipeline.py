#!/usr/bin/env python3
"""One-line entry point: python FULL_CODE/detector/run_pipeline.py  (see --help)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stocksentry.pipeline import main  # noqa: E402

if __name__ == "__main__":
    main()
