import sys
from pathlib import Path

DETECTOR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DETECTOR))
sys.path.insert(0, str(DETECTOR / "tools"))
