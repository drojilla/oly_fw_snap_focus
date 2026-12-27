"""Offline host-side viewer and editor for a PEN-F E122 3101 Snap lens roster.

This tool never touches a camera, firmware, boot, update or calibration path. It
only reads and rewrites host-side roster JSON and reuses the already reviewed
wire encoders and validators. It invents no new encoding, field, identity or
budget.

Roster JSON schema
------------------
A roster is one source class (``BIN`` built-in table, or ``SD`` SNAP TEST card)
holding 1..``MAX_LENSES`` lenses. Each lens entry is exactly the lens object that
``make_sd_profile.measurements`` already validates (``identity`` + the seven
``presets`` slots), so this tool reuses that validator unchanged::

    {
      "roster": "<optional label>",
      "source": "BIN" | "SD",
      "labels": {"<32-hex identity>": "<optional display name>", ...},
      "lenses": [
        {"identity": "<32 hex>",
         "presets": {"300": {"source": "...", "pulse": <int>, "tolerance": <int>},
                     "500": null, "1000": ..., "2000": ..., "3000": ...,
                     "5000": ..., "inf": ...}},
        ...
      ]
    }

``source`` and ``lenses`` are required; ``roster`` and ``labels`` are optional.
A ``new-lens.json`` for ``swap`` is the same schema with exactly one lens and
``source == "BIN"``.

Identities are the synthetic ``file_cases.IDS`` placeholders. The real firmware
16-byte lens tokens are NOT captured yet (NEEDS-PHYSICAL), so this tool runs in
synthetic mode: every identity is treated as a synthetic test token. The encoded
footprint is identity-value independent (fixed 44-byte records), so the sizes it
reports are the real tables' true sizes; the modelled code-space margin is still
unproven (MODELLED, NEEDS-PHYSICAL).
"""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from calibration_loading import make_sd_profile as sd
from snap_focus_calibration import mount_profile, preset_mask, PRESETS_MM

# Modelled native code-space, reused as-is from the round-62..68 study. Keyed by
# lens count: encoded table bytes and the native_sd_a margin with estimates.
# These are MODELLED and still unproven on hardware (NEEDS-PHYSICAL).
LAYOUTS = HERE.parents[1] / "penf_snap_integration/code_space/lens_layouts.json"

SOURCES = ("BIN", "SD")
MAX_LENSES = sd.wire.MAX_LENSES
RECORD_BYTES = sd.wire.RECORD.size  # fixed 44-byte <16s14H> record


class RosterError(ValueError):
    """A roster or lens file that must fail closed with a clear message."""


def _read_json(path):
    """Read a .json file through the reviewed size-limited reader."""
    try:
        return sd.read_json(Path(path))
    except (ValueError, OSError) as exc:
        raise RosterError(f"{path}: {exc}") from exc


def _require(obj, required, optional, label):
    if type(obj) is not dict:
        raise RosterError(f"{label} must be a JSON object")
    keys = set(obj)
    missing = set(required) - keys
    if missing:
        raise RosterError(f"{label} is missing {', '.join(sorted(missing))}")
    extra = keys - set(required) - set(optional)
    if extra:
        raise RosterError(f"{label} has unexpected keys {', '.join(sorted(extra))}")


def _labels(document):
    labels = document.get("labels", {})
    if type(labels) is not dict or not all(
            type(key) is str and type(value) is str for key, value in labels.items()):
        raise RosterError("labels must map identity hex strings to display names")
    return labels


def load_roster(path):
    """Validate a roster file and return (source, profiles, labels).

    Reuses ``make_sd_profile.measurements`` for the lens objects, so a malformed
    roster fails closed with that validator's message. Duplicate identities are
    rejected here because ``measurements`` keeps duplicates for the encoder to
    catch; the viewer refuses them up front.
    """
    document = _read_json(path)
    _require(document, ("source", "lenses"), ("roster", "labels"), f"Roster {path}")
    source = document["source"]
    if source not in SOURCES:
        raise RosterError(f"Roster source must be one of {', '.join(SOURCES)}")
    labels = _labels(document)
    try:
        profiles = sd.measurements({"lenses": document["lenses"]}, synthetic=True)
    except (ValueError, OSError) as exc:
        raise RosterError(f"{path}: {exc}") from exc
    # Apply the roster's declared source so the mount preview is honest.
    profiles = [replace(profile, source=source) for profile in profiles]
    seen = set()
    for profile in profiles:
        if profile.lens_id in seen:
            raise RosterError(f"Duplicate lens identity {profile.lens_id}")
        seen.add(profile.lens_id)
        _validate_rows(profile, path)
    return source, profiles, labels


def _validate_rows(profile, path):
    """Reject any row the reviewed wire validator would reject, up front."""
    for row in profile.rows:
        try:
            sd.validate_row(row)
        except ValueError as exc:
            raise RosterError(f"{path}: {exc}") from exc


def _preset_cells(rows):
    """One readable line per preset slot in wire order, present or absent."""
    cells = []
    for mm in PRESETS_MM:
        slot = "inf" if mm is None else str(mm)
        row = rows.get(mm)
        if row is None:
            cells.append(f"    {slot:>4}: --")
            continue
        cells.append(f"    {slot:>4}: pulse={row.nominal_pulse} tolerance=\u00b1{row.observed_deviation}")
    return cells


def do_list(args):
    source, profiles, labels = load_roster(args.roster)
    tag = "SD (SNAP TEST)" if source == "SD" else "BIN (built-in)"
    print(f"roster {args.roster}: source={tag}  lenses={len(profiles)}/{MAX_LENSES}")
    for index, profile in enumerate(profiles):
        mounted_source, rows = mount_profile(profile.lens_id, (profile,))
        name = labels.get(profile.lens_id, "(unnamed)")
        mask = preset_mask(rows)
        if mounted_source is None:
            note = "  NOT MOUNTABLE (no usable rows)"
        elif mounted_source == "SD":
            note = "  SNAP TEST"
        else:
            note = ""
        print(f"  [{index}] {profile.lens_id}  {name}")
        print(f"      source={source}  presets={len(rows)}/7  mask=0b{mask:07b}{note}")
        for cell in _preset_cells(rows):
            print(cell)
    print("Synthetic placeholder identities. Real firmware tokens are NEEDS-PHYSICAL.")


def _resolve_slot(selector, profiles):
    """Return the index named by a 0-based integer or a 32-hex identity."""
    if type(selector) is str and len(selector) == 32:
        if not re.fullmatch("[0-9a-fA-F]{32}", selector):
            raise RosterError("Invalid identity format: expected 32 hexadecimal digits")
        for index, profile in enumerate(profiles):
            if profile.lens_id == selector.lower():
                return index
        raise RosterError(f"No lens slot with identity {selector}")
    try:
        index = int(selector)
    except (TypeError, ValueError):
        raise RosterError("Slot must be a 0-based index or a 32-hex identity") from None
    if not 0 <= index < len(profiles):
        raise RosterError(f"Slot index {index} is out of range 0..{len(profiles) - 1}")
    return index


def load_single_lens(path):
    """Load a one-lens BIN roster used as the replacement for a swap."""
    document = _read_json(path)
    _require(document, ("source", "lenses"), ("roster", "labels"), f"New lens {path}")
    if document["source"] != "BIN":
        raise RosterError("A swap replacement must be a BIN lens (source=BIN)")
    labels = _labels(document)
    try:
        profiles = sd.measurements({"lenses": document["lenses"]}, synthetic=True)
    except (ValueError, OSError) as exc:
        raise RosterError(f"{path}: {exc}") from exc
    if len(profiles) != 1:
        raise RosterError("A swap replacement file must hold exactly one lens")
    _validate_rows(profiles[0], path)
    return profiles[0], labels


def do_swap(args):
    source, profiles, labels = load_roster(args.roster)
    if source != "BIN":
        raise RosterError("swap replaces a built-in slot; the roster must be source=BIN")
    index = _resolve_slot(args.slot, profiles)
    new_profile, new_labels = load_single_lens(args.new_lens)
    new_profile = replace(new_profile, source="BIN")
    # A replacement may not collide with a different slot that stays in place.
    for other, profile in enumerate(profiles):
        if other != index and profile.lens_id == new_profile.lens_id:
            raise RosterError(f"Duplicate lens identity {new_profile.lens_id} already in slot {other}")
    replaced = profiles[index]
    profiles = list(profiles)
    profiles[index] = new_profile
    # A swap replaces one slot, so the count never grows; load_roster already
    # caps the roster at MAX_LENSES. Encode the whole roster so an invalid
    # outcome fails closed before anything is written.
    _encode(profiles, args.roster)
    labels = {key: value for key, value in labels.items() if key != replaced.lens_id}
    labels.update(new_labels)
    out = {
        "roster": f"swapped from {Path(args.roster).name}",
        "source": "BIN",
        "labels": labels,
        "lenses": [_lens_document(profile) for profile in profiles],
    }
    _write_new_json(args.out, out)
    print(f"slot [{index}] {replaced.lens_id} -> {new_profile.lens_id}")
    print(f"wrote {args.out}: {len(profiles)}/{MAX_LENSES} lenses, source=BIN")
    print("Synthetic placeholder identities. Real firmware tokens are NEEDS-PHYSICAL.")


def _lens_document(profile):
    """Rebuild a lens object (identity + seven presets) for output JSON."""
    rows = {row.preset_mm: row for row in profile.rows}
    presets = {}
    for mm in PRESETS_MM:
        slot = "inf" if mm is None else str(mm)
        row = rows.get(mm)
        presets[slot] = (None if row is None else
                         {"source": "synthetic", "pulse": row.nominal_pulse,
                          "tolerance": row.observed_deviation})
    return {"identity": profile.lens_id, "presets": presets}


def _write_new_json(path, document):
    out = Path(path)
    if out.suffix.lower() != ".json":
        raise RosterError("Choose a new .json output path")
    try:
        with out.open("x", encoding="utf-8") as stream:
            json.dump(document, stream, indent=2, ensure_ascii=True)
            stream.write("\n")
    except OSError as exc:
        raise RosterError(f"{path}: {exc}") from exc


def _encode(profiles, path):
    """Encode a roster and read it back, failing closed on any wire error."""
    try:
        data, _ = sd.encode(profiles, synthetic=True)
        reread = sd.read_sd(data, synthetic=True)
    except (ValueError, OSError) as exc:
        raise RosterError(f"{path}: {exc}") from exc
    return data, reread


def _layout_margin(count):
    """Reuse the modelled native_sd_a margin for this lens count, if present."""
    if not LAYOUTS.is_file():
        return None
    try:
        layouts = json.loads(LAYOUTS.read_text(encoding="utf-8"))["layouts"]
        row = layouts.get(str(count))
        if row is None:
            return None
        return row["table_bytes"], row["native_sd_a"]["margin_with_estimates"]
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise RosterError(f"{LAYOUTS}: modelled layout table is unreadable ({exc})") from exc


def do_size(args):
    source, profiles, _ = load_roster(args.roster)
    data, reread = _encode(profiles, args.roster)
    # Prove the decode against the ORIGINAL input (sorted the way the encoder
    # orders records), not against the encoder's own re-decode of its output.
    expected = [profile.rows for profile in sorted(profiles, key=lambda p: p.lens_id)]
    ok = [profile.rows for profile in reread] == expected
    count = len(profiles)
    print(f"roster {args.roster}: source={source}  lenses={count}/{MAX_LENSES}")
    print(f"record size: {RECORD_BYTES} bytes (fixed <16s14H>)")
    print(f"encoded file: {len(data)} bytes "
          f"(header {sd.wire.HEADER.size} + {count}x record {RECORD_BYTES} + CRC {sd.wire.CHECK.size})")
    print(f"round-trip encode->read_sd rows match: {ok}")
    margin = _layout_margin(count)
    if margin is None:
        print("code-space margin: no modelled layout for this lens count")
    else:
        table_bytes, estimate = margin
        print(f"MODELLED code-space margin (native_sd_a, {count}-lens layout): "
              f"table={table_bytes} bytes, margin_with_estimates={estimate} bytes")
        print("  baseline 2-lens BIN margin +392 B; each extra 44 B record costs 44 B "
              "(3-lens -> +348). MODELLED and still UNPROVEN.")
    print("Synthetic placeholder identities; real firmware tokens and the margin "
          "are NEEDS-PHYSICAL.")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)

    listed = sub.add_parser("list", help="Print every lens, its source, mask and presets")
    listed.add_argument("roster", type=Path)
    listed.set_defaults(func=do_list)

    swap = sub.add_parser("swap", help="Replace one BIN slot with a new measured lens")
    swap.add_argument("roster", type=Path)
    swap.add_argument("slot", help="0-based slot index or 32-hex lens identity")
    swap.add_argument("new_lens", type=Path, metavar="new-lens.json")
    swap.add_argument("out", type=Path, metavar="out.json")
    swap.set_defaults(func=do_swap)

    size = sub.add_parser("size", help="Encode, round-trip and report bytes and modelled margin")
    size.add_argument("roster", type=Path)
    size.set_defaults(func=do_size)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except RosterError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
