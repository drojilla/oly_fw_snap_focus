# Snap preference storage on PEN-F E122 3.1 build 3101

**Keep the preset and enabled preference in memory.** Neither candidate is
qualified for a firmware write. The strongest lead for one camera-wide
preference is Mode key `0x83b4`. Its owner is unknown. A second lead, ACTIVE
part 1 of ID 19, follows the bank copies and has a demonstrated stock writer.
Both survive a modeled save preparation and RAM reload. Neither has evidence
of persistence through a real power cycle or of safe handling on update.

The question covers a preset and an enabled flag. I treat the latter as a
possible user preference only. [SF-011](SF-011.md#persistent-data) still
starts Snap off, falls back to 2 m for invalid data and keeps active state,
confirmation and request identity volatile. A bank transition must disarm
Snap before applying the new bank. No record format, persistence code or
change to this contract is proposed here.

## Static survey

All addresses are CPU addresses unless marked as offsets. The main mapping
starts at `0x60021020`. The [probe](storage/probe.py) reads the following six
ID maps from the lookup starting at `0x602f037b`. The first halfword of each
entry is the record key field. Some extended slots are zero.

| Decimal ID range | Table | Entry bytes |
| --- | --- | ---: |
| 0–1273 | `0x603fa158` | 4 |
| 1500–1518 | `0x603fb540` | 4 |
| 3000–3022 | `0x603fb5b8` | 2 |
| 4000–4021 | `0x603fb58c` | 2 |
| 10000–10120 | `0x603fb5e6` | 4 |
| 15000–15262 | `0x603fb7ca` | 4 |

### Standalone Mode records

The type `0x54` default object at `0x6010c444` has 873 records. Starting at
`+8`, read a little-endian u16 key and u16 count, then advance over the
data rounded up to four bytes. In this object the low three key bits
1, 2, 4 and 5 correspond to element widths 1, 2, 4 and 1. The zero terminator
is at `0x601286b8`. Working data instead aligns each field to its element
width from `0x61b7bac8`. The separate directory has eight bytes per slot
at `0x61c281e4 + 8 * (key >> 4)`. The native check below verifies this
reconstruction for the full directory.

Of these records, 20 keys are absent from all 1,722 map entries. Three
are the bank, LIVE and ACTIVE arrays themselves. Only three of the 20
declare exactly one u32. The counts below are little-endian raw matches
in the main payload, including data and incidental instruction bytes.

| Key | Default header | Working RAM | Key as u16 / u32 | Assessment |
| --- | --- | --- | ---: | --- |
| `0x83b4` | `0x6010cb80` | `0x61b7bd10` | 61 / 0 | Zero default. Best lead for a global preference, subject to ownership review. |
| `0x8844` | `0x601233d4` | `0x61b9246c` | 609 / 3 | Zero default. Stock code passes this number to a helper outside the six maps. Exclude pending identification. |
| `0x9954` | `0x601276b8` | `0x61b961d8` | 92 / 2 | Nonzero factory default. Preserve it until its semantics are known. |

For all three, the probe found zero u32 literals for the working pointer or
directory slot in either cached or uncached form. Lookup by key, computed
addresses, other processors and other components remain possible. None has a
documented spare designation. The remaining unmatched records, alignment
gaps and space beyond the packed end at `0x61b96750` have no verified
allocation for Snap. Checksum coverage alone cannot establish that an area is free.

### Banked cells

All 1,274 ordinary IDs have distinct nonzero-key (key, index) pairs.
Only 956 occur in the named backup schema in decoded component `0106`,
payload offset 20,710,368, length 272,896. For example, ID 39 has no name
there but maps to record `0x84f9`. A missing name cannot establish a spare.

Each of the 54 mode/submode descriptors at `0x603c891c` points to one of
24 tables with the same 866 IDs. A row is a u16 ID, part byte and pad byte.
The [HSL contract](../../docs/color/pen-f/SETTINGS_STORAGE.md) reserves
part 1 of 931–966. The partition is exhaustive for these filters.

| IDs | Selection | Decision |
| ---: | --- | --- |
| 238 | At least one filter selects part 1 | Exclude for stock use. |
| 36 | Only part 0 selected, part 1 used by HSL | Exclude both parts. |
| 592 | Only part 0 selected, outside HSL | Screen part 1 for other writers. |
| 408 | Absent from all filters | All have mappings. Other paths can still access both parts. |

Of the 592, 332 share HSL's membership pattern in seven further ID lists.
They occur in `0x603ca5ca` (1,315 IDs), `0x603cb3dc` (856) and
`0x603cba8c` (855). They are absent from `0x603ca598` (25),
`0x603cb010` (478), `0x603cb3cc` (2) and `0x603cb3d0` (6). The list
references are in `0x602c5a86..0x602c615c`. Fifty of the 332 lack a backup
name. I chose the lowest matching ID, 19, as a reproducible witness.
Its stock part 0 controls record view and its current record key is
`0x81e1`. Its alternate is at `0x61b94cec` in ACTIVE and
`0x61b7d1fc + bank * 0x27d0` in the saved banks. Shared list membership
alone cannot qualify any of the 332.

The [array declarations](../../docs/color/pen-f/STRUCTURES.md) exceed the
ranges used by the copy helpers. The 18 trailing words of `0x85d4`,
one of `0x8b54` and two of `0x8b64` are outside the tested bank mapping.
The stride is 2,548 words. There are no two-word gaps between banks.
ID 1274 fails the ACTIVE setter control. These tails have no verified
access or lifecycle contract.

### Save and reload references

The [existing shutdown investigation](../../tools/penf_profile_context_probe.py)
identifies a storage sequence at `0x606efb9e..0x606efd27`. The main image
contains references to `0x602f0d18` at `0x606efbd5` and `0x606efc6e`.
Raw call candidates at `0x602f0d4d` and `0x602f0db8` target the dispatcher
at `0x6007561f`. Calls to preparation `0x600733d8` occur at
`0x60075650`, `0x600756c8` and `0x60075703`. Reload `0x6007333e` has
candidates at `0x6007589f` and `0x600758f1`. These links do not establish
which request or backing copy a physical shutdown or restart selects.

## Bounded GNU MN10300 results

The [saved evidence](storage/evidence.json) contains input hashes, window
hashes, counts and outcomes. Stock instructions ran with synthetic callers,
stack, Mode contents and pointers. The only modeled register was a read
of zero at `0x8050`. Store and validator fixtures set the diagnostic
suppression halfword at `0x6181e3c0` to 2. Unknown accesses, unexpected
stops and exhausted instruction budgets fail the probe.

1. **Directory and access.** The builder at `0x60074640` received the
   default records, working data base and a zeroed directory. All 4,096
   entries matched the independent layout above. With overrides disabled,
   `0x600751c5` and `0x600750ee` wrote and read key `0x83b4`, index 0,
   using that directory. A separate case used the ACTIVE setter and getter
   at `0x602f0710` and `0x602f06e7` for ID 19, part 1. Each write changed
   only the intended word in the entire 128 KiB Mode image.
2. **Save controls.** For each candidate the unchanged pair returned
   without reaching the backend. A single changed word caused
   `0x600733d8` to advance the counter, restore the zero halfword sum
   and reach `0x600720e1` with length `0x20000`, source `0x61b7bac0`
   and backing pointer `0xa1ef2c00`. Execution stopped at entry. Backing
   RAM was unchanged. The harness explicitly supplied the prepared image
   to a separate `0x6007333e` run with a fresh destination. The full
   image and getter results matched. Flipping one bit in each candidate
   made validator `0x600734e3` reject it. No programming, fallback after
   corruption, write scheduling or power loss was simulated.
3. **C1–C4.** The [routing fixture](../../tools/penf_color_controls_probe.py)
   at `0x6075fb08` supplied modes 53–56, an unlocked state and a modeled
   return at `0x602bdaa5`. It selected pairs (1,5), (2,6), (3,7), (4,8).
   Separately, `0x602f067a` stored nine distinct two-part fixtures including
   Current. `0x602f063e` recalled them in reverse order. The global word
   stayed fixed. The alternate followed each bank. Whole-image comparisons
   covered synthetic [HSL witnesses](../penf_snap_integration/coexist.py),
   other banks and array tails. The batch of nine copies ran in RAM,
   separately from the save checks.
4. **Filtered transfers.** In both directions at `0x602c5f5d` and
   `0x602c5e7b`, bank 1 with mode/submode 3/0 selected 856 IDs and zero
   second parts. Bank 5 with 3/2 selected 855 IDs including 167 second
   parts. The complete results matched the tables, including part 0
   fallback for selected IDs absent from the filter. Both candidates
   survived. These cases do not exercise [registered recall and its
   staging phase](../../docs/color/pen-f/EDIT_AND_CAPTURE_MAP.md#4-bank-changes-and-publication-timing).
5. **Reset.** `0x602bdd92` with bank 0 ran the `0x602c6125` reset of
   both parts of 855 IDs and copied ACTIVE into Current. The separate
   prefix `0x602bde5b..0x602bde98` restored both parts of all 1,274 IDs
   and two synthetic staging arrays from `0x603c8bb0`. Both paths
   replaced the alternate with its stock default and left the global
   word intact. The global word could therefore outlive a reset.
   Neither window establishes the complete menu reset policy.
6. **Other writers.** A synthetic frame at `0x61109240` after
   a comparison call supplied ID 19, part 1 and a marker. A matching result
   reached the setter at call site `0x6110924c` and read it back through
   `0x61109261`. A mismatch left Mode unchanged. This generic branch
   bypasses the mode filters. No parser or external access was tested.
   A separate three-instruction window at `0x6107f075` passed `0x8844`
   and zero to `0x6108312f`. This is a counterexample to inferring
   absence of references from the six maps. The callee was not executed.

## Evidence still needed

- **Ownership.** Resolve the 16-bit matches, computed lookups, direct
  offsets, other component accesses, factory uses and migration code for
  `0x83b4`. Obtain a spare designation or equivalent positive evidence
  of exclusive use. For ID 19, account for every alternate getter and
  setter, including the diagnostic branch. Preserve part 0 and HSL.
- **Lifecycle.** Trace dirty-state scheduling, serialization, shutdown,
  startup source selection, every reset class, registration, temporary
  recall and [backup/restore](../../docs/protocols/pen-f/SETTINGS_BACKUP.md).
  Decide global versus per-bank semantics and how a reset invalidates
  the preference before allocating a record. No named Snap backup exists.
- **Updates and hardware.** No camera tests or updater execution took
  place. [HSL experience](../../docs/color/pen-f/HSL_TABLES.md#extended-range-integration)
  shows that returning to stock can retain settings. Neither retention
  nor erasure of these candidates is established. Review migration,
  version rejection and safe fallback first. Separate approval and
  physical evidence would then be needed across power cycles, C1–C4,
  resets and supported update/restore transitions, comparing stock
  settings and HSL before and after each operation. No automatic
  activation or focus confirmation can follow from a stored flag.

## Reproduction

Run from the repository root at base `50c7b78` plus this supplement.
The first command needs only Python 3.12 and the saved files. The second
also requires the two decoded inputs from [REPRODUCING.md](../../REPRODUCING.md)
and the [verified GNU engine](penf-build-verified.json). No boot checkpoint
or network access is required.

```sh
python3 -B -S research/penf_snap_focus/storage/test_evidence.py -v
python3 -B -S research/penf_snap_focus/storage/probe.py --compare
python3 -B tools/penf_disasm.py --refs 0x602f0d18
python3 -B tools/penf_disasm.py --refs 0x6007561f
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

Omit `--compare` from the storage probe to print the JSON to stdout.
The two raw reference searches require the main image. The other suites
retain their original baselines. SHA-256 identities follow.

| Input | SHA-256 |
| --- | --- |
| Stock container, [manifest provenance](firmware-decode-manifest.json) | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Decoded main `0100` | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| Decoded resource `0106` | `be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d` |
| GNU engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |

## Proposed index additions

Each block contains one literal line. No shared index was changed.

`research/penf_snap_focus/SNAP-FOCUS-STATUS.md` under Proposed interface and persistence

```md
- [Storage survey](STORAGE.md) found no qualified persistent preference. Keep Snap off at restart.
```

`research/penf_snap_focus/OFFLINE-PLAN.md` in Follow-up verification

```md
| SF-011 | [Storage probes](STORAGE.md) checked two RAM reloads, nine bank copies and two reset paths. Ownership and physical persistence remain open. |
```

`research/penf_snap_focus/README.md` below the topic links

```md
[Snap preference storage and reproduction](STORAGE.md)
```

`RESEARCH.md` below the status link

```md
The [3101 storage survey](research/penf_snap_focus/STORAGE.md) could not establish exclusive use of Mode key `0x83b4`.
```

`ROADMAP.md` below SF-011

```md
- [ ] Qualify [Snap preference storage](research/penf_snap_focus/STORAGE.md) across power cycles, C1–C4, resets and updates.
```

`research/penf_snap_integration/PLAN.md` below the phase table

```md
[Storage evidence](../penf_snap_focus/STORAGE.md) is separate from SF-016. The virtual preference still has no firmware binding.
```
