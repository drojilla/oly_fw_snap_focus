# PEN-F 3101 manifest, distance logs and lock assignments

Olympus PEN-F E122 stock 3.1 build 3101, starting at `d1c5931`.
The [budget test](../penf_snap_focus/calibration_loading/test_evidence.py)
now reads the controller size and SHA-256 from [`verify.BASELINE`](verify.py).
Rounds 49 and 50 recorded the same 2,526-byte controller but different
`snap_focus_ui.py` hashes. Substituting either a wrong size or a wrong
hash in memory failed the test. [Coexistence](COEXISTENCE.md) and the
[source inventory](ENGINE-SOURCES.md) now use the [current manifest link](README.md#checks).

The [standalone mockup](../../docs/focus/pen-f/prototype/snap-flow.html)
uses `metres(2)` at startup and on deferred restore. The [Node test](test_lab.py)
caught both old messages and now checks `2.0 m` alongside a pending `3.0 m`.
The [round 50 manifest](integration-r50.json) still applies. It tracks
`index.html` and excludes the standalone page and test files.

## Lock services

The [oracle](lock_oracle.py) matches all 18 [assignment rows](afl_assignments/README.md#per-assignment-result)
and all 158 [saved handler cases](afl_assignments/evidence.json). Target AF
remaps 13 IDs to AFL in 112 cases, including four forced IDs. The four
arrows and the fixed key retain profile selection. For those five keys
in target AF and all 18 in the alternate handler, MF 0 skips the direct
AFL request and MF 2 requests AFL. Both paths bypass the ordinary guard.
No AEL request was observed at those boundaries. The oracle stays unchanged.

These are desktop checks of saved modeled GNU results. No new native
execution, device access or firmware output. Physical dispatch, exposure
retention, display rendering and optical focus remain unverified.

## Verification

Offline CI and the published counts passed, including 17 loading tests.
The focus suite passed 312 main and 56 supplementary tests. Integration
passed 259 tests and skipped GNU readiness. All 685 scenarios and 9,262
events matched. Chromium checked 296 LCD/EVF views at each of 320, 420
and 820 px. The generator verified 64 synthetic frames and both label sets.

Run from the repository root with the [offline prerequisites](../../docs/tooling/OFFLINE_CHECKS.md).
The comparison uses `hold` for the ordinary MF 0 exposure route and
`other` for unrelated assignments before remapping.

```sh
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
python3 -B research/penf_snap_integration/verify.py --browser "$(command -v chrome-headless-shell)"
(cd research/penf_snap_integration && python3 -B -S - <<'PY'
from afl_assignments.test_evidence import KEYS
from lock_oracle import REMAPPED, service

cases = [(k, r) for k, row in KEYS.items() for r in row["alternate"]]
assert len(KEYS) == 18 and len(cases) == 158
assert REMAPPED == {k for k, r in cases if r["profile"] is None}
for key, r in cases:
    context = {"0x60bafbf1": "alternate", "0x60badc80": "target"}[r["handler"]]
    route = "afl" if r["profile"] == 2 else "hold" if r["value"] in (None, 2247) else "other"
    expected = {None: "other", "AFL1": "afl"}[r["request"]]
    for result in (0, 1):
        assert service(key, route, context, result) == expected
        if r["profile"] == 2:
            assert service(key, "denied", context, result) == "afl"
PY
)
```

| Record | SHA-256 |
| --- | --- |
| Integration | `224351628dc117040072749f717d0c18e6fc184062d1d712aef147a255ccfee9` |
| Saved assignments | `088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070` |
| Strip page | `6b874149cf9bb6c42b58e60a3e1fe44707e47b5e62910d8d572366b9d41b0e4e` |
| Lab tests | `4897c7cc55d2521209f3989737215fed6d7215d8881270e48bddbc8d72d90846` |
| Loading tests | `a067d47dea5d8262bada0a19311c06f034f97e3d209041d91517708985aa2e73` |

## Proposed index entry

Suggested for [PLAN.md](PLAN.md). The other indexes need no changes.

```md
- [Round 51](ROUND-51.md) checks distance logs and compares the lock oracle with 158 saved cases. The round 50 manifest still applies.
```
