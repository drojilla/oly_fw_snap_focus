# Captured lens identity fields vs the stock maker branch

**STATIC cross-check.** Two lens identities were read from the diagnostic shell
(`lens data lens 001`, LENS_INFO_CHARACTER) and reconciled into the 16-byte Snap
key by [`lens_identity`](calibration_loading/lens_identity.py). This note checks
those real reads against the stock identity-parsing path that
[LUMIX-STOCK-PATHS](LUMIX-STOCK-PATHS.md#identity-and-the-panasonic-branch)
recovered by static analysis. No camera, firmware execution or new addresses are
introduced here; every address is quoted from that report.

## What the firmware parses

On a type 5 `0x20`/`0x40` setup reply the parser reads a two- or four-byte
reference into `+0x23c`, copies **six ID bytes** from reply offset 2 or 4 to
`+0x240` (at `0x60161354` or `0x60163b2f`), and copies the next **32 bytes**
(the name) to `+0x246`. Those three fields — reference, six ID bytes, 32-byte
name — are exactly the `ref`, `id` and `name` the shell prints, so the key uses
the fields the firmware itself reads at setup, not a shell-only view.

Byte 0 of the ID selects the maker branch:

- `0x60163a11` takes leading bytes `02 00` or `03 00` as the Panasonic family and
  switches to type 5 mode `0x53`, labelled `M_DATA_PANA` at `0x601b84fa`.
- `0x601639e1` requires **two leading zero ID bytes** for the other setup branch.
- A 19-entry table at `0x601b1b78` is keyed on the **first four ID bytes**, the
  prefix held in the high half; one entry each carries `02 00` and `03 00`.

## The two captured reads land on the predicted branch

| Lens | `ref` | `id` (6 bytes) | Prefix | Stock branch it satisfies |
| --- | --- | --- | --- | --- |
| Lumix G 14/F2.5 II | 24100 | `02 00 0a 0a 00 0c` | `02 00` | Panasonic, `0x60163a11` → `M_DATA_PANA` |
| Olympus M.17mm F1.8 | 34100 | `00 00 10 0a 00 00` | `00 00` | two zero ID bytes, `0x601639e1` |

Both real prefixes match the branch the static analysis predicted from the byte 0
test, and both names arrived as 32-byte fields, as the `+0x246` copy expects.
This raises the earlier `NEEDS-PHYSICAL` doubt over whether the firmware reads
these identity bytes at all: it does, and the observed prefixes drive the
documented maker split.

## What stays a file-format convention

Grounded by this check: the identity **fields** (reference, six ID bytes, name)
are real firmware fields, and the maker prefix is meaningful. Still this format's
own choice, correct only if the unwritten Snap mount path derives its 16 bytes the
same way: the big-endian order of the reference (the MN10300 is little-endian) and
the six zero padding bytes in [`sd_identity`](calibration_loading/lens_identity.py).
The table at `0x601b1b78` keys on four ID bytes only, so the reference is kept in
the Snap key to separate two products a prefix alone would not; confirming that two
Panasonic models need the reference to differ is still open and would need another
`lens data lens 001` read. The serial number field is unit-specific and is not
stored. The command-distance → arrival confirmation loop remains `NEEDS-PHYSICAL`.
