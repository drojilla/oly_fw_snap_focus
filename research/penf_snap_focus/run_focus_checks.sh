#!/bin/sh
set -eu
research_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo_dir=$(CDPATH= cd -- "$research_dir/../.." && pwd)
cd "$research_dir"

python3 -B -m unittest -v test_snap_focus_model test_snap_focus_calibration test_snap_focus_controller test_focus_landmarks test_snap_focus_ui
python3 -B check_focus_landmarks.py "$repo_dir/analysis/penf_3.1/00_0100_403a0020.decoded.bin"

results=$(mktemp)
trap 'rm -f "$results"' EXIT
PYTHONPATH="$repo_dir/tools" python3 -B check_focus_native.py > "$results"
python3 -B -c 'import json, sys; rows = json.load(open(sys.argv[1])); print(sum(map(len, rows.values())), "bounded native cases passed.")' "$results"
