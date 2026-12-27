# Round 70 · An offline BIN/SD lens-roster viewer and editor, plus a non-technical lens-profile guide

**A host-side command-line tool, `lens_roster.py`, lets the owner see which
lenses a Snap roster holds and swap a built-in (BIN) lens slot, entirely
offline.** It reads and rewrites host-side roster JSON and reuses the already
reviewed wire encoders and validators without reinventing them. It never touches
a camera, firmware, card, boot, update or calibration path, and it builds no
installable artifact. This round adds the tool, an example roster and swap lens,
a `test_lens_roster.py` suite, a non-technical owner guide, and this report. No
`code_space` source, JSON, pin, engine, round-68/69 file or wire encoder changed.

This round is offline: no stock instruction ran, and no camera, card, image,
flashing or physical placement was involved. Boot, update, calibration and HSL
paths are unchanged. Scope is Olympus PEN-F E122 stock 3.1 build 3101.

## What the tool does

[`lens_roster.py`](../penf_snap_focus/calibration_loading/lens_roster.py) has
three subcommands, all offline and read-only except for the single new file that
`swap` writes.

- **`list <roster.json>`** — print each lens: its 16-byte identity (hex), its
  friendly label, its source (BIN, or SD marked **SNAP TEST**), the preset mask
  (which of the seven distances it covers), and the drive step and `±` tolerance
  per preset. Read-only. (STATIC behaviour; the values shown are MODELLED/example.)
- **`size <roster.json>`** — encode the roster through the existing
  [`make_sd_profile.encode`](../penf_snap_focus/calibration_loading/make_sd_profile.py),
  round-trip it through `read_sd`, and report the byte size, the fixed 44-byte
  record size, and the MODELLED code-space margin for that lens count (reused
  from the pinned [lens_layouts.json](code_space/lens_layouts.json)).
- **`swap <roster.json> <slot-identity-or-index> <new-lens.json> <out.json>`** —
  replace one BIN slot with a new measured lens and write a new roster JSON. It
  enforces `MAX_LENSES` (4), rejects duplicate identities, refuses to run on an
  SD roster, refuses to overwrite an existing file, and validates every row with
  the reviewed `validate_row` before writing. It never grows the lens count.

The roster schema is the lens object that `make_sd_profile.measurements` already
validates (`identity` + seven `presets`), wrapped with a roster-level `source`
(`BIN`/`SD`) and an optional `labels` map. A `new-lens.json` for `swap` is the
same schema with exactly one BIN lens. Nothing new was invented: identities,
presets, the 44-byte record, the CRC and the 1..4 lens budget all come from the
existing files.

## Reproducible offline checks

```
python3 research/penf_snap_focus/calibration_loading/lens_roster.py list \
    research/penf_snap_focus/calibration_loading/example_roster.json
python3 research/penf_snap_focus/calibration_loading/lens_roster.py size \
    research/penf_snap_focus/calibration_loading/example_roster.json
python3 research/penf_snap_focus/calibration_loading/lens_roster.py swap \
    research/penf_snap_focus/calibration_loading/example_roster.json 1 \
    research/penf_snap_focus/calibration_loading/example_lens_25mm.json /tmp/out.json
```

## Example roster and sizes

[example_roster.json](../penf_snap_focus/calibration_loading/example_roster.json)
is a two-lens BIN roster under the synthetic test identities
`file_cases.IDS[0]` (a 17 mm-like lens, seven distances) and `file_cases.IDS[1]`
(a 14 mm-like lens with a documented far collapse).
[example_lens_25mm.json](../penf_snap_focus/calibration_loading/example_lens_25mm.json)
is a one-lens BIN replacement under `file_cases.IDS[2]` (a 25 mm-like lens, seven
independent presets), the SD-candidate that could take a freed BIN slot.

| Roster | Lenses | Encoded bytes | CRC-32 (placeholder identity) |
| --- | ---: | ---: | --- |
| example_roster.json | 2 | 104 | `06697b2f` |
| example_lens_25mm.json | 1 | 60 | `8221c9d1` |

The 104-byte two-lens figure matches round 68. The sizes are exact (the record
is fixed-width), so they are the real tables' true sizes; the CRC values depend
on the synthetic placeholder identities (NEEDS-PHYSICAL).

## Modelled code-space margin (reused, not re-measured)

`size` reports the `native_sd_a` margin for the roster's lens count straight from
the pinned [lens_layouts.json](code_space/lens_layouts.json). These are MODELLED
and still **unproven on hardware**, exactly as earlier rounds left them.

| Lenses | Encoded table bytes | MODELLED margin with estimates |
| ---: | ---: | ---: |
| 1 | 60 | +436 |
| 2 (BIN baseline) | 104 | +392 |
| 3 | 148 | +348 |
| 4 | 192 | +304 |

Each extra lens adds one fixed 44-byte record and costs 44 bytes of margin. The
Snap record is fixed-width regardless of how many preset slots a lens fills, so
the real values move no byte. The +392 baseline itself remains unproven for
release (MODELLED, not STATIC), as in [round 68](ROUND-68.md) and
[round 69](ROUND-69.md).

## Tests

[calibration_loading/test_lens_roster.py](../penf_snap_focus/calibration_loading/test_lens_roster.py)
(19 tests) covers: the example roster validates and carries its declared source;
`source` must be BIN/SD; duplicate identities and over-`MAX_LENSES` rosters fail
closed; the `list` output shape and the SD SNAP-TEST marking; the `size`
round-trip and byte count for every lens count 1..4; `swap` by index and by
identity; `swap` rejecting duplicates, refusing to grow past four, requiring a
BIN roster and a single BIN replacement, and refusing to overwrite or write a
non-`.json` target; and malformed JSON, out-of-range or non-hex slots, and an
invalid pulse window all failing closed with a message, never a traceback. The
suite lives in the nested `calibration_loading/` directory (no `__init__.py`), so
it runs under the `calibration_loading` workflow step but is **not** counted by
the published discovery total, the same as the round-68/69 nested tests.

## Non-technical owner guide

[snap-lens-profiles.en.md](../../docs/focus/pen-f/guides/snap-lens-profiles.en.md)
explains in plain language that the built-in (BIN) table holds up to two lenses
(17 mm + Lumix 14 mm II planned), the SD card holds up to four experimental
profiles shown as SNAP TEST, and the 25 mm is the SD candidate that could take a
BIN slot if the Lumix fails; it shows how to `list`, `size` and `swap`, and it is
honest that nothing is proven on camera. English only for now; Spanish and
Japanese will follow, as with the existing Snap Focus user guide.

## What stays open (NEEDS-PHYSICAL)

- **Identities are synthetic placeholders.** The real firmware 16-byte lens
  tokens are not captured, so the example files use `file_cases.IDS`. The
  footprint is identity-value independent, so the byte sizes hold; the CRCs are
  for the placeholders only. (NEEDS-PHYSICAL)
- **Optics and focus values are examples.** The example rosters' step/tolerance
  values are synthetic, chosen only so the tool has something to run on; whether
  the Lumix 14 mm works at all is unconfirmed. (NEEDS-PHYSICAL)
- **The code-space margin is MODELLED.** The +392/+348 figures come from the
  pinned two-lens layout and are still not proven on hardware. (NEEDS-PHYSICAL)
- **No on-camera use.** Nothing here consumes a roster on stock; the tool only
  reads and rewrites host-side JSON. (NEEDS-PHYSICAL)
