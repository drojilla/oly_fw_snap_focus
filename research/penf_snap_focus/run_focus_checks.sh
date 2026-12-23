#!/bin/sh
set -eu
if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--compare" ] && [ "$1" != "--offline" ]; }; then
    echo "Usage: $0 [--offline|--compare]" >&2
    exit 2
fi

research_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo_dir=$(CDPATH= cd -- "$research_dir/../.." && pwd)
cd "$research_dir"

supplement_files=0
for name in test_evidence.py probe.py evidence.json; do
    if [ -f "deferred_switches/$name" ]; then
        supplement_files=$((supplement_files + 1))
    fi
done
case "$supplement_files" in
    0) echo "Deferred switch supplement absent. Skipping deferred switch checks." >&2 ;;
    3) ;;
    *) echo "Incomplete deferred switch supplement. Expected test_evidence.py, probe.py and evidence.json." >&2
       exit 1 ;;
esac

python3 -B -m unittest discover -v -s . -p 'test_*.py'
if [ "$supplement_files" -eq 3 ]; then
    python3 -B -S deferred_switches/test_evidence.py -v
fi
python3 -B -S fn_release/test_evidence.py -v
python3 -B -S storage/test_evidence.py -v
python3 -B -S clutch_source/test_evidence.py -v
python3 -B -S ../penf_snap_integration/coexistence_stock/test_evidence.py -v
python3 -B -S ../penf_snap_integration/afl_assignments/test_evidence.py -v
if [ "${1-}" = "--offline" ]; then
    echo "Model and saved evidence checks finished. No stock instructions were executed."
    exit 0
fi
python3 -B check_focus_landmarks.py "$repo_dir/analysis/penf_3.1/00_0100_403a0020.decoded.bin"

results=$(mktemp)
trap 'rm -f "$results"' EXIT
PYTHONPATH="$repo_dir/tools" python3 -B check_focus_native.py > "$results"
python3 -B -c 'import json, sys; rows = json.load(open(sys.argv[1])); print(sum(map(len, rows.values())), "bounded native cases passed.")' "$results"
if [ "${1-}" = "--compare" ]; then
    cmp "$results" focus-native-results.json
    echo "Native results match the saved report byte for byte."
    python3 -B -S phase4_arguments.py --compare
    if [ "$supplement_files" -eq 3 ]; then
        python3 -B -S deferred_switches/probe.py --compare
    fi
    python3 -B -S fn_release/probe.py --compare
else
    python3 -B -S fn_release/probe.py > /dev/null
fi
