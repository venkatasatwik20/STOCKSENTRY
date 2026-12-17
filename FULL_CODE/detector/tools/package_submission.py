#!/usr/bin/env python3
"""Build the team zip exactly as the R1 rules ask: a zip of a FRESH git clone.

    python FULL_CODE/detector/tools/package_submission.py [--team Ze2k26040] [--out ..]

Checks before zipping:
  * the top level holds only README.md, submission/, FULL_CODE/, .gitignore (and LICENSE)
  * submission/R1_predictions.csv is committed and passes the official evaluate.py format checks
  * no data/, models/, .env, .venv/ or node_modules/ in the clone, and no file over 50 MB
Only committed files are packed: commit first. The CI folder .github/ is left out of the zip.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import evaluate  # noqa: E402
from stocksentry import config  # noqa: E402

ALLOWED_TOP = {"README.md", "submission", "FULL_CODE", ".gitignore", "LICENSE"}
FORBIDDEN = {"data", "models", ".env", ".venv", "node_modules"}


def fail(msg: str) -> None:
    sys.exit(f"PACKAGING STOPPED: {msg}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--team", default="Ze2k26040")
    ap.add_argument("--out", default=str(config.PROJECT_ROOT.parent))
    a = ap.parse_args(argv)
    root = config.PROJECT_ROOT
    dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--", "submission", "README.md"],
                           capture_output=True, text=True, check=True).stdout.strip()
    if dirty:
        fail(f"commit these first:\n{dirty}")
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / f"{a.team}_R1"
        subprocess.run(["git", "clone", "-q", str(root), str(clone)], check=True)
        shutil.rmtree(clone / ".git")
        # GitHub can only run CI from .github/ at the repository root; it is repository
        # plumbing, not project code, so it stays out of the zip (whose top level the rules fix).
        if (clone / ".github").exists():
            shutil.rmtree(clone / ".github")
        top = {p.name for p in clone.iterdir()}
        if top - ALLOWED_TOP:
            fail(f"not allowed at the top level: {sorted(top - ALLOWED_TOP)}")
        for need in ("README.md", "submission", "FULL_CODE"):
            if need not in top:
                fail(f"missing {need}")
        bad = [str(p.relative_to(clone)) for p in clone.rglob("*") if p.name in FORBIDDEN]
        if bad:
            fail(f"these must not be in the zip: {bad[:5]}")
        big = [str(p.relative_to(clone)) for p in clone.rglob("*") if p.is_file() and p.stat().st_size > 50e6]
        if big:
            fail(f"files over 50 MB: {big}")
        sub = clone / "submission" / "R1_predictions.csv"
        if not sub.exists():
            fail("submission/R1_predictions.csv is not committed")
        try:
            s, _ = evaluate.load_submission(str(sub))
        except evaluate.FormatError as e:
            fail(f"evaluate.py rejects the submission: {e}")
        out = Path(a.out) / f"{a.team}_R1.zip"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(clone.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(clone.parent))
    print(f"{out}  ({out.stat().st_size / 1e6:.1f} MB, {len(s):,} submission rows, top level: {sorted(top)})")


if __name__ == "__main__":
    main()
