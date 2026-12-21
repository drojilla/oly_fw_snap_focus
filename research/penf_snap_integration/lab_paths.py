"""Read the existing probes and reference controller from this checkout."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FOCUS = HERE.parent / "penf_snap_focus"
TOOLS = ROOT / "tools"


def add_inputs():
    for path in (FOCUS, TOOLS):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
