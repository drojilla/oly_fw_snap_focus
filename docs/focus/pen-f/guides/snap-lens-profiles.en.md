# Snap Focus lens profiles: what fits and how to list or swap them (owner's guide)

**Olympus PEN-F E122 · Stock 3.1 build 3101 · English guide, draft of 2026-12-27**

**Languages:** English (Spanish and Japanese versions will follow, as with the
[Snap Focus user guide](snap-focus-user-guide.en.md))

> **Draft preview — nothing here is proven on a camera.** No Snap firmware has
> been built, installed or tested on a camera. The lens tables below use
> *synthetic placeholder identities* and example focus values: the real firmware
> lens tokens and the real optics have not been captured yet, so every number is
> a model, not a measurement from your camera. Read this as a preview of how the
> lens roster will be organised. The engineering status lives in
> [SNAP-FOCUS-STATUS.md](../../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md).

## Two places a lens profile can live: BIN and SD

A Snap Focus "lens profile" is the small table that tells the camera how far to
drive the lens for each of the seven Snap distances (0.3, 0.5, 1, 2, 3, 5 m and
infinity). There are two places these profiles can live.

- **BIN — the built-in table.** This is baked into the Snap build. The default
  plan holds **up to two built-in lenses**: the Olympus 17 mm f/1.8 and the
  Panasonic Lumix G 14 mm f/2.5 II (planned, not yet confirmed on hardware).
  A BIN lens just works when Snap is on, with no card.
- **SD — the card table (SNAP TEST).** The SD card can hold **up to four
  experimental profiles**. A lens loaded from the card is shown on screen as
  **SNAP TEST**, so you always know you are using an unverified card profile
  rather than a built-in one. The card is for trying a lens before it earns a
  built-in slot.

Either way, a roster never holds more than **four** lenses in total, and each
lens profile is a fixed **44 bytes**.

## The 25 mm: an SD candidate that could move into BIN

The Olympus 25 mm f/1.8 is the current **SD candidate**: it ships on the card as
a SNAP TEST profile. It is not built in yet. If the Lumix 14 mm turns out not to
work on the camera, the 25 mm could take that freed-up **built-in (BIN) slot**
instead. That promotion is a later decision, once there is real camera evidence.
The tool below is how you would make that swap on the host side, offline.

## Seeing what a roster holds: `list`

The `lens_roster.py` tool reads a roster file and prints what is inside it. It
never touches a camera, firmware or card — it only reads and rewrites host-side
JSON. There is a ready-made example roster to try it on.

```
python3 research/penf_snap_focus/calibration_loading/lens_roster.py list \
    research/penf_snap_focus/calibration_loading/example_roster.json
```

For each lens it shows the identity, its friendly name, whether it is BIN or SD
(SNAP TEST), which of the seven distances it covers, and the focus step and
tolerance for each distance. An SD roster is clearly marked **SNAP TEST**.

## Checking the size: `size`

The `size` command encodes the whole roster the same way the camera would read
it, reads it back to prove the round-trip, and reports the byte size plus the
*modelled* code-space headroom.

```
python3 research/penf_snap_focus/calibration_loading/lens_roster.py size \
    research/penf_snap_focus/calibration_loading/example_roster.json
```

A two-lens built-in table is **104 bytes**. Each extra lens adds one 44-byte
record. The modelled code-space margin is **+392 bytes** for the two-lens
baseline and would still be **+348 bytes** with a third lens. These margin
figures are a model only and are **not yet proven on hardware**.

## Swapping a built-in lens: `swap`

`swap` replaces **one** built-in slot with a new measured lens and writes a new
roster file. It never changes the original. It keeps the roster valid: it refuses
to go over four lenses, refuses two lenses with the same identity, and refuses a
new file that already exists.

You name the slot either by its position (0 for the first lens, 1 for the second)
or by its identity. The example below replaces the second built-in lens with the
25 mm example lens and writes the result to a new file.

```
python3 research/penf_snap_focus/calibration_loading/lens_roster.py swap \
    research/penf_snap_focus/calibration_loading/example_roster.json \
    1 \
    research/penf_snap_focus/calibration_loading/example_lens_25mm.json \
    my-new-roster.json
```

If anything is wrong — a bad slot, a duplicate lens, a malformed file — the tool
stops with a short message and writes nothing. Run `list` on the new file to see
the result.

## Honest status

Everything here runs offline on host-side files. What is **not** settled yet
(NEEDS-PHYSICAL): the real firmware lens identities, the real optics and focus
values for every lens, whether the Lumix 14 mm works at all, and whether the
modelled code-space margin holds on the camera. The identities and focus numbers
in the example files are synthetic placeholders chosen only so the tool has
something to run on. The full engineering detail is in the
[calibration loading notes](../../../../research/penf_snap_focus/calibration_loading/README.md)
and the [Snap Focus status](../../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md).
