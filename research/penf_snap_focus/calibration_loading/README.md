# Loading Snap calibration on PEN-F E122 3.1 build 3101

**Start calibration with the first-generation M.Zuiko Digital 17 mm f/1.8.**
The planned default BIN pairs it with the Panasonic Lumix G 14 mm f/2.5 II
(H-H014A). Each lens needs its own calibration and acceptance on camera.
The experimental read-only SD file holds up to four profiles (**SNAP TEST**),
including the M.Zuiko Digital 25 mm f/1.8 or a replacement for a known identity.
If the Lumix has problems in testing, an independently accepted 25 mm
takes its BIN slot. If real adapter costs rule out two slots, keep only
the 17 mm in the BIN.

Promote validated records together at the next planned release. This avoids
rebuilding for each adjustment and removes the card dependency for established
lenses. Promotion still needs a new BIN and a separately approved installation.
If a lens must graduate without *any* future BIN, only permanent SD loading
meets that requirement among the viable research leads.

No calibration, loader, storage allocation or camera operation is qualified.
[SF-009](../SF-009.md) still lacks measured positions. This study runs stock
instructions offline and tests a host format. It supplies no installation,
boot, update, HSL or camera calibration changes.

## Prepare an SD profile offline

1. Follow the [measurement plan](../physical/TEST-PLAN.md). Measure from
   the sensor plane, review optical references and check both approaches.
   Manual photographs alone cannot establish pulses.
2. Run [the analyzer and preset audit](../OPTICAL-ANALYSIS.md#compare-two-sessions)
   on the reviewed observations. Check independent position evidence,
   held-out shots and optical agreement. For each accepted preset transcribe
   the baseline candidate's `nominal_pulse` as `pulse` and its
   `observed_deviation` as `tolerance`, including zero. Keep the requested
   limit and the source report for review. Mark everything else
   `null`, including distances excluded by the verified lens minimum.
3. Give [make_sd_profile.py](make_sd_profile.py) a private JSON summary
   like the synthetic example below. Use one to four lenses, each with a
   verified 32-digit hexadecimal identity and exactly seven keys in mm
   including `inf`. Real accepted rows require `"source": "observed"`.
   The script checks the declaration. It cannot verify the measurements
   or derive an identity from a lens name. No real token is known yet.

```json
{
  "lenses": [{
    "identity": "00000000000000000000000000000002",
    "presets": {
      "300": null, "500": null, "1000": null, "2000": null, "3000": null,
      "5000": {"source": "synthetic", "pulse": 410, "tolerance": 6},
      "inf": {"source": "synthetic", "pulse": 414, "tolerance": 5}
    }
  }]
}
```

Save this [test case](file_cases.py) as `photos/example.json` and run from
the repository root. The test should show mask `0x60` and two rows.

```sh
cal=research/penf_snap_focus/calibration_loading
python3 -B -S "$cal/make_sd_profile.py" photos/example.json photos/example.dat --synthetic
```

For observed data use a new output name such as `photos/FOCUS.DAT` and
omit `--synthetic`. The flag marks the entire run as a test, including
mixed files with `synthetic` or `non-observed` rows. Keep test files off
cards. Wire v4 has no provenance field. Archive the JSON with the file.
Each lens must supply at least one usable row. Both writer and reader
require unsigned 16-bit integers. For a present row, take
`radius = max(1, stored)` before any caller limit. Require
`radius <= pulse <= 65535 - radius`. A zero deviation therefore allows
nominal pulses 1..65534. Explicit rows at 0 and 65535 fail.
Only `null` encodes the absent pair `(0, 0)`. The generator checks
every interval and remounts every identity before writing. Bit 0 means
300 mm and bit 6 means infinity.

The preview shows the stored deviation and the [effective tolerance](../../penf_snap_integration/ROUND-47.md#effective-pulse-limit)
for a stable mount with no additional minimum distance or tighter request.
Four identical synthetic samples at 1200 pulses give
`2000 pulse=1200 stored_tolerance=0 effective_tolerance=1 window=1199..1201`
for the 2 m slot. The [boundary tests](test_profiles.py) show windows
`0..2` at pulse 1 and `65533..65535` at pulse 65534 for SD and BIN.
The model applies `max(1, min(requested, stored))` when using a mounted
row. The file and the mounted row preserve the measured zero.

**Native reader requirement.** The detached reader accepts
stored tolerance 0 on an otherwise valid present row. Check the full
window above before minimum-distance filtering, using wide arithmetic.
For a selected row apply the same
one-pulse floor, `max(1, min(requested, stored))`, after validating both
limits. Use the stored limit for an omitted request. Never apply the
floor to an absent slot or use it to repair an invalid row. The
[native controller check](../../penf_snap_integration/CONTROLLER.md#native-sd-reader)
passed with synthetic buffers. Physical SD transfer remains open.

4. Only after separate approval and qualification of the loader, copy the
   reviewed file on the computer to `SNAP/FOCUS.DAT` under the card root.
   **SNAP TEST** marks experimental SD selection. Usable SD replaces the
   entire matching BIN profile. Grey slots stay unavailable. A missing,
   ignored or empty SD profile permits BIN fallback. A malformed matching
   row blocks both. See [the full policy](#3-hybrid-staging-and-promotion).

## BIN table preview

[lens_table.py](lens_table.py) lists the model's [symbolic test fixture](../../penf_snap_integration/nominal-presets.json).
It has no verified 16-byte identity. Start an editable JSON definition
with the first addition. Use the example above for this offline exercise.

```sh
cal=research/penf_snap_focus/calibration_loading
id=00000000000000000000000000000002
python3 -B -S "$cal/lens_table.py" list
python3 -B -S "$cal/lens_table.py" add "$id" --profile photos/example.dat \
  --synthetic --sd --output photos/one.json
python3 -B -S "$cal/lens_table.py" list --table photos/one.json --sd
```

Use `add` for a new identity or `replace` for an existing one, supplying
`--table current.json` and a fresh `--output next.json`. Both import
one complete record by identity after checking **all** records and the
CRC. Declare the input with `--observed` or `--synthetic`. Test status
persists across edits. Use `remove ID --table current.json --output next.json`
to drop a record. Retain one to four lenses. Each preview carries the
CRC-32 of its canonical v4 data. Listing revalidates it.

The tool checks BIN alone by default. To preview the owner's plan, use
two records and add `--sd` for option A. The [partial native budget](../../penf_snap_integration/code_space/README.md#one-to-four-built-in-lenses)
uses a 104-byte BIN table. The measured objects leave 600 bytes in
section 1, reduced to **48 bytes with estimates**. The SD
file's profile count is independent. Neither tool reads or writes firmware images.

## Decision

| Route | Feasibility and evidence | Principal risk | Owner workflow | Still needed on the camera |
| --- | --- | --- | --- | --- |
| Persistent settings only | Reject. The candidate holds four bytes. Stock can read, write, shadow and reset it. Zero bytes established as free. | Collisions, shared saves, loss or stale data after reset, no portable backup | Would require a new provisioning and recovery mechanism for each table change | Prove exclusive allocation, serialization, wear, recovery, migration and backup. A new approved design would be necessary. |
| SD only for later lenses | Plausible. Main accepts supplied 8.3 paths and constructs FAT reads in emulation. No new BIN per lens once a loader exists. | Every new lens depends on owner-controlled media and card lifetime. A length result can exceed the requested buffer. | Put a trusted table on each card. Replace it offline when adding lenses. | Qualify a read-only worker, media and lens identity, bounds, CRC, deadlines, cancellation and indicators. |
| Hybrid staging and promotion | Preferred for calibration. Same SD implementation cost, plus a small growing table. Validated lenses work independently of the card. | Promotion entails a firmware release. Old staging files must fail safely. | Tune on SD, validate, batch promotions, verify installation, retire staged entries | All SD requirements during testing, plus per-lens SD precedence, visible TEST status, code space and a hardware report for each promoted build. |

**Evidence key.** S denotes static analysis of the pinned inputs or the linked
repository findings. N denotes bounded native execution on GNU MN10300 with
synthetic RAM and explicit models. D denotes a proposal, host test or estimate.
P denotes an unresolved physical requirement. There were zero physical tests.
Addresses below are CPU addresses unless explicitly identified as offsets or
container addresses. Function names describe observed roles.

## 1. Persistent settings

### Ownership and capacity

**S + N.** The [storage survey](../STORAGE.md) and its [results](../storage/evidence.json)
place the zero-default header at `0x6010cb80`. Our native directory rebuild
checks all 4,096 slots. Key `0x83b4` has one u32 at `0x61b7bd10`, directory
slot `0x61c2c3bc`, Mode offset `0x250`. The descriptor constructor fragment
`0x60074826..0x6007488f` on a cleared descriptor sets type `0x54`, backing
`0xa1ef2c00`, a null second pointer, defaults `0x6010c444`, working image
`0x61b7bac0` and length `0x20000`. The corresponding backing word is
`0xa1ef2e50` (cached alias `0x61ef2e50`).

**N. Exclusive access is disproved.** The native diagnostic argument branches
at `0x60073d30` and `0x60073c5b` accept the key through the stock numeric
parser. With CPU number zero and overrides off, the setter at `0x600751c5`
changes exactly that word in a synthetic Mode image. The read branch obtains
the matching pointer, count 1 and value 4660 through `0x600750ee`. The
fixtures supply argument pointers after name recognition and suppress output.
No shell or external access was exercised.

**N. A second collision occurs in RAM.** With the same directory and the
[stock parameter parser fixture](../../../tools/penf_sd_debug_probe.py), a
synthetic one-element entry for this key yields this sequence.

| Getter point | Value |
| --- | ---: |
| Before import | 4660 |
| After parsing at `0x60073802` and installing at `0x600745a1` | 12345 |
| After the typed setter requests 300 | 300 |
| After clearing at `0x600745d2` | 4660 |

The entire underlying Mode image stayed unchanged. A successful readback
can refer to the override. Avoid the stock parameter import for Snap.

**S + N. Reference accounting.** The [saved report](evidence.json) includes
the base and descriptor references and a raw call census. The 61 little-endian
halfword matches in main break down as follows.

| Count | Interpretation and limit |
| ---: | --- |
| 1 | Default header. No occurrence in the six setting-ID maps. |
| 52 | Middle bytes of aligned words in the main address range. Prefer that alignment when matches overlap. Address shape alone cannot prove use. |
| 3 | At `0x604eb908`, `0x606dde65`, `0x608ee0a2` isolated instructions load full main-range addresses. |
| 3 | `0x602526f8` crosses a return boundary. At `0x605645f2` and `0x60579076` a stack adjustment ends and a register move begins. Native frame controls distinguish these cases. |
| 2 | `0x601b0323` and `0x601b0b43` fall at byte 19 in rows 6 and 5 of arrays selected by descriptors 11 and 13, zero-based. All 19 descriptors at `0x601b1b78` span count × 32 bytes each. The native search at `0x60161b38..0x60161b70` selects the corresponding pointer fields. Array semantics remain open. |

The four decoded components 0100/0101/0106/0102 have 61/20/44/159 raw u16
matches, zero u32 key matches and zero exact u32 references to the working,
directory or backing word in either alias. These scans do not resolve computed
access, live pointers or arbitrary parameter inputs. In main alone the raw
relative-call search finds 2,321 getter, 332 pointer-getter and 291 setter
candidates. This is a counterexample to exclusivity, **not an exhaustive
semantic inventory** of all possible readers and writers. The ordinary
feature owner, other processors, external tooling and indirect uses remain
unknown. No spare designation follows from this scan.

**D, using S widths.** Use seven u16 nominal pulses and seven u16 acceptance
tolerances, in the [controller's preset order](../snap_focus_calibration.py).
That is 28 bytes even before identifying the lens. With a proposed opaque
16-byte identity each record is 44 bytes. A shared 12-byte versioned header
and four-byte CRC give 60 bytes for one lens, 192 for four (48 words).
The v1 SD file uses the same sizes. Even a compact
four-byte identity would need 144 bytes for four with that header and CRC.

**S.** Excluding the bank arrays, the largest of the 17 records outside
the six maps are `0x6bcd` (128 bytes), `0xfa64` (108), `0x83e4` (80) and
`0x83f2` (40). None is proven free. The array tails total 21 words in
different records. The 592 first-part-only, non-HSL filter candidates are
settings with alternate semantics, including stock-writable ID 19. Exclude
all HSL IDs 931–966, both parts, across all banks. Their 36 alternate
words per bank belong to [H/L](../../../docs/color/pen-f/SETTINGS_STORAGE.md).
No concatenation of unknown fields, padding, calibration flash or raw
flash allocation is justified.

### Save, reset, Workspace and stock restoration

- **N.** A synthetic frame at `0x602f0d2b` inside the shutdown-related
  helper, with the preceding service, first store and diagnostic output
  modeled successful, reaches dispatcher `0x6007561f`, then Mode preparation
  at `0x600733d8` from `0x60075703`. A one-word difference advances the
  counter from 7 to 8 and repairs the additive halfword checksum. The
  probe stops at `0x600720e1` with the full 131,072-byte request. Backing
  RAM remains unchanged. The earlier [storage cases](../STORAGE.md#bounded-gnu-mn10300-results)
  cover the unchanged pair, handoff to a separate reload and corruption.
- **S + P.** Those lengths say nothing about physical erase count, endurance
  or write amplification. The two table triples around `0x6002f18c` and
  `0x6002f1a8` associate the same buffer and length with `0x400e0000` and
  `0x40100000`. Comparisons around `0x60071606` group these addresses.
  The descriptor here exposes only one backing pointer. Atomic commit,
  physical copy selection, torn-write recovery and wear limits are unknown.
  Never save per adjustment or introduce an independent flash writer.
- **N + P.** Starting at `0x600758eb`, a modeled failure from the Mode
  reload at `0x6007333e` and suppressed logging reach `0x600749c2` with
  selector 7. The stock unpacker restores **all 873 records**, including
  zero for this word, checked across the image before `0x60074a95`.
  Earlier Current and full ACTIVE reset windows preserve this global word.
  A menu factory reset, a failed-load fallback and a bank reset have
  different evidence. Which path a physical reset takes and what persists
  afterwards remain open.
- **S + N.** The decoded 0106 [Workspace schema](../../../tools/penf_settings_backup_probe.py)
  at offset 20,710,368 spans 272,896 bytes. All 1,116 named IDs occur in
  the maps. Neither names nor the 1,792 flag rows list the raw key. Two
  kind-2 bank-1 exports at `0x602c1950`, varying only this standalone
  word, produce identical 33,964-byte outputs. A separate restore trailer
  at `0x602c27da` preserves the marker and all 36 ACTIVE alternate witnesses
  in the saved bank while writing the supplied stock saturation change.
  Mode/submode 4/0 and the flag service are modeled. No USB transfer,
  other bank coverage or reboot is implied. The [named HSL extension](../../../docs/protocols/pen-f/SETTINGS_BACKUP.md)
  has separate export/import handling and physical evidence. Snap has none.
- **S + N.** In [USB UpdateInitiate](../../../docs/protocols/pen-f/USB_UPDATE.md)
  the conditional setter call at `0x60ac3a03` concerns `0xa011`. The
  isolated request construction at `0x60ac3a0a`, after that call, uses
  native type-9 and Mode directory fixtures. It resolves device 3 and
  prepares six halfwords `(1,1,0,0,0,0)` with the Mode selector at +8
  clear. Stop at dispatcher entry, before submission. The raw direct-call
  scan of `0x60b1cbb5..0x60b1e000` covering the SD client and part of
  the shared update code finds none of the six surveyed services.
  All four stock container components start at or above `0x403a0000`.
- **N + P.** Stock code can also consume the backing data in bulk.
  At `0x61107c71..0x61107ca8` the relocated stock copy from
  `0xa1ef2c00` transfers 16 KiB, including the marker, to a synthetic
  allocation. The later file path was not executed. Neither a component
  replacement nor that diagnostic copy establishes retention or erasure.
  Treat settings after [stock restore](../../../docs/boot/pen-f/RECOVERY.md)
  as potentially stale. Full migration, reset, USB restore, power loss
  and HSL coexistence require separate verification.


## 2. A runtime SD file

### Running main and task context

**S.** There are independent clients beyond updater task 95. The service
reader at `0x60b84679` uses a Wi-Fi test CSV path and a 1,024-byte request
through `0x60b4b2d5 → 0x60ab6162`. The [event recorder](../../../docs/protocols/pen-f/DEBUG_FILES.md)
reader at `0x606fa8f8` also calls the file layer at `0x605926dc`. Neither
client establishes an ordinary photo-mode trigger. The DCF path has a call
at `0x60584001` to discovery at `0x605843a3`, followed on the import path
by `0x60584466 → 0x6007561f` and the parameter importer at `0x6007363b`.
The [SD parameter mechanism](../../../docs/protocols/pen-f/WIFI_DEBUG.md)
searches a specific directory and pattern. Its deferred callback is later
than the import. Do not reuse its directory, parser, overrides, callback
or debug functions.

**N.** [The file probes](sd_reader.py) isolate the following windows.
The running main can construct a read of a supplied 8.3 file in a supplied
directory. No working physical mount or complete read has been demonstrated.

1. With drive input zero, CPU0 and modeled current task 17 or 64,
   `0x6059a278 → 0x6059c8db` distinguishes task 17 but both reach
   `0x6059f903`. A modeled 1 for input `0x1506` at `0x60198e64` leads
   to gate result 1. Zero reaches more checks at `0x60589fdf`. The
   physical meaning of this input is unconfirmed. With CPU number 1 the
   gate itself requests queue 34, command `0x2000f`. CPU number at
   `0x8050` is the only modeled hardware input. Task selection is synthetic.
2. With the gate return supplied independently, bit 0 set gives client
   status `0x1301`. With zero, the stock client at `0x60ab6162` accepts
   the proposed `SNAP\FOCUS.DAT` and an independent `LAB/TEST.DAT`.
   Both yield the expected space-padded FAT names. The client requests
   128 and 72 bytes, passes queue 34 and command `0x72` to `0x6006d323`,
   and on modeled return releases the allocations. Name conversion
   executes in stock code. These two examples do not qualify arbitrary
   names, long paths or allocation failures.
3. The harness hands the first request to the separate FILECLBK router
   at `0x60598ac0`, following the [existing transport fixture](../../../tools/penf_sd_path_probe.py).
   Task 17's consumer entry is `0x60598a2c`. With a synthetic requester
   64 and reply queue 36 the router selects `0x2001` at `0x605926dc`.
   The stock read path `0x605929e3` constructs lookup operation `0x1001`
   for `0x60590d07` with the directory, filename and callback
   `0x60592ad2`. This is a combined lookup/read operation. No independent
   public open/read/close handle contract was identified.
4. The callback runs separately against a synthetic FAT short entry. At
   `0x60592aec` the indirect lookup is replaced by cluster 7. The
   callback reports `0xe0a` locally and copies the directory size. The
   enclosing search return is modeled as zero independently. A missing
   callback leaves the cluster sentinel and produces `0xe0c`. On a hit,
   `0x60592b30` requests operation `0x1003` at `0x6058a1d4`. Two further
   128-byte temporary allocations are modeled sequentially. Volume lookups,
   logging, transport, allocator and lower FAT results are supplied.
   No media bytes are copied. The client buffer stays poisoned.
5. The separate post-mount fragment at `0x6058b834` sets the drive-zero
   flag at `0xa1c87ad4` on injected success and clears it on failure.
   For operation `0x1003`, zero reaches the diagnostic boundary
   `0x6059c646` with `0xd0e`. One passes that check to `0x605a0b34`.
   Neither boundary establishes a ready card. The [startup trace](../../../docs/boot/pen-f/STARTUP.md#sd-dependencies-are-a-separate-trace)
   stopped before real mount success. The flag is no ownership lock.

**N. Length is metadata.** Inputs and outputs are bytes except for the
512-byte sector count. Successful lower returns are injected even when
the destination has received nothing. On error the caller's count stays
at its initial value.

| Directory size | Requested | Sectors requested | Client status | Count after return |
| ---: | ---: | ---: | ---: | ---: |
| No match | 512 | No read | `0xe0c` | 512 |
| 0 | 512 | 0 | 0 | 0 |
| 255 / 256 / 257 | 512 | 1 | 0 | 255 / 256 / 257 |
| 513 | 512 | 1 | 0 | 513 |
| 256 with injected read error | 512 | 1 | 1 | 512 |
| 193 | 193 | 1 | 0 | 193 |

**D + P.** Require an independently confirmed transfer with bounds and
EOF semantics, using an aligned whole-sector scratch buffer. Reject
nonzero status, short or unproven transfer, zero size and sizes above
192 *before* using the count as a memory bound. Never size a copy or
allocation from an unchecked directory field. Confirm the lower layer's
sector geometry, cache coherence, FAT variants, DMA destination and
behavior on malformed directories and torn reads. An unverified size or copy disqualifies the SD input.
BIN remains eligible on a stable mount. Uncertain mount or outstanding
work still blocks a request. The current trace cannot prove a copy.

### File proposal and failure policy

**Owner decision, 2026-12-23.** Snap v1 assumes the owner controls
the card. The CRC detects accidental corruption only. **It provides
no protection against tampering.** Neither authorship, freshness nor
optical quality follows from a valid CRC. Use owner-controlled files.
See the [v2 roadmap](../../../ROADMAP.md#per-lens-calibration-before-the-second-lens).

**D.** [Host parser](calibration_file.py), fixed read-only path
`SNAP/FOCUS.DAT` relative to the card root. Integers are unsigned,
little-endian. Everything after the header has fixed widths. No strings,
indirect offsets, executable content, lens commands or camera addresses.

| Offset | Bytes | Rule |
| --- | ---: | --- |
| 0 | 4 | ASCII `SNAP` |
| 4, 5 | 1 each | Wire version 4, count N from 1 through 4 |
| 6, 8, 10 | 2 each | Decimal model 122, build 3101, total length exactly `16 + 44*N` |
| 12 | 44 × N | Strictly increasing, unique 16-byte binary identities, each followed by seven (u16 nominal pulse, u16 tolerance) pairs |
| 12 + 44 × N | 4 | CRC-32 as returned by Python `zlib.crc32` over the header and records |

The order is 0.3, 0.5, 1, 2, 3, 5 m and infinity. Snap v1 uses a new
wire revision to avoid reinterpreting experimental versions 1 to 3
with different ordering, absent markers or lengths. The file ends
immediately after the CRC. The only possible lengths are 60, 104, 148
and 192 bytes.

The 44-byte record reserves **(0, 0)** for an absent preset. Each marker yields a `None` slot with
no acceptance interval. A zero pulse with any other tolerance is invalid.
Each present slot requires its [full effective window](#prepare-an-sd-profile-offline)
to fit in 0–65,535. The owner accepted touching and overlapping windows for one
lens on 2026-12-23. Distances increase strictly by slot, ending at
infinity. The host checks explicit SD rows in that order and rejects duplicates.
Nominal pulses may repeat or change direction. Zero deviation is valid.
Validate every slot of the matching record before filtering by minimum
distance. A malformed row for a different lens has no effect on this one.

Match slots to presets by index before dropping absent pairs. Pass only
present rows to [the mounted profile](../snap_focus_calibration.py).
Seven absent slots give the SD candidate mask `0x00`. The
[mount lookup](#3-hybrid-staging-and-promotion) then checks BIN for
the same identity. The synthetic 45 mm example omits 0.3 m and yields
`0x7e`. Its eligibility is illustrative. No 45 mm limit has been measured.
The inclusive window limits independent D1/AD evidence. The selected
row's tolerance is stored as `Calibration.observed_deviation`. Validate
both limits as unsigned 16-bit integers, take the smaller and apply the
[one-pulse minimum](../SF-009.md#calibration). The pulse itself must
stay in range. For example, the synthetic 17 mm rows at 5 m (410 ± 6)
and infinity (414 ± 5) both admit 409–416. A fresh reading of 417 can
confirm infinity alone. The same rule applies to SD and BIN. These
values supply neither motion parameters nor proof of focus. Retain all
[SF-008](../SF-008.md) motion, completion, timing and takeover checks.

**D + P.** Identity is a proposed lossless 16-byte token, with zero and
all-ones reserved. A qualified adapter must match manufacturer, model,
revision, firmware, optical configuration and individual copy where needed.
The mapping and any required per-copy identifier remain unproven. Refuse
ambiguous identities, truncation, aliases and unqualified conditions.
A qualifying record must come from the measurement workflow, with
observed deviation and independent optical evidence archived separately.

**D.** Clear any previous eligibility before attempting a load. Use
private scratch and make the following decisions in order.

1. Check the mounted identity and the independent BIN inventory, even
   with `data=None`. Require a frozen set of at most four valid 16-byte
   keys. An empty set permits SD-only testing. Reject invalid metadata
   for the mount with both sources disabled. No card content can repair
   a bad BIN inventory.
2. Ignore the entire SD file on a bad byte type, magic, wire version,
   model, build, size, count or CRC. Validate the complete identity
   directory before inspecting row values. A reserved, duplicate or
   descending identity anywhere invalidates the file. The result is
   the same as a missing file, even if a damaged match occurs first.
3. No exact match leaves BIN eligible. With a match, check its seven
   pulse windows. A malformed row vetoes BIN for this lens. A valid
   but empty or fully filtered profile permits BIN. Never reuse a
   previous card, nearest lens, nominal 2 m or partially parsed record.
   A successful load still starts disarmed.

**D + P.** Schedule once after positively established stable photo mode,
mount and lens attach, or after an explicit experimental reload while
idle. No polling in shutter, AF, display, interrupt or FILECLBK context.
The queue service has send and receive calls at `0x6006d388` and
`0x6006d39e` (S). A synchronous request from the consumer itself risks
self-wait. Qualify an existing permitted worker, lock ordering, bounded
completion/cancellation, priority, stack and heap before integration.
No safe task, worst-case latency or timeout is known. Inhibit loading
during capture, card writes, format, USB, power transitions or uncertain
mount state. Never mount, repair, unlock, create or update a file for
Snap. On a write-protected card allow only confirmed read-only operation.
Treat a refusal like absence.

Bind the immutable result to the card insertion generation, lens session
and load attempt. On removal, swap, timeout, mode change or lost ordering,
withdraw staged eligibility and any Ready indication immediately. Ignore
late completions, retain outstanding buffers until quiescent, and require
a fresh load and explicit selection even with the same card and lens.
Prevent stale publication by rechecking generations at commit and use.
A card can be malicious below the file parser. Physical and further
offline work must cover filesystem error behavior as well as payloads.


## 3. Hybrid staging and promotion

**D. Precedence.** After file and identity validation, check every row
of the matching SD record before applying the minimum distance. Select
one whole profile for the current mount.

| Matching SD record | Usable BIN rows | Result after a clean sample, clearance and Fn1 |
| --- | --- | --- |
| File ignored or missing | One or more | BIN alone. Show **SNAP** without a TEST mark. |
| File ignored or missing | None | Fn1 shows **Lens not supported**. |
| Malformed row in this record | Any | No source. All seven positions stay grey. Fn1 shows **Lens not supported**. |
| Valid with at least one usable row | Any | SD alone. Show **SNAP TEST**. Missing SD positions stay grey. |
| Absent, empty or entirely below minimum | One or more | BIN alone. Show **SNAP** without a TEST mark. |
| Absent, empty or entirely below minimum | None | All seven positions stay grey. Fn1 shows **Lens not supported**. |

A malformed matching SD row disables Snap for that lens until fixed or removed.
The host rejects a wrong row identity, an unknown, repeated or out-of-order distance,
an invalid row structure, an invalid field or an effective window outside
the unsigned 16-bit range. Even a bad row below the minimum blocks the whole record
and BIN fallback. A rejection applies to the exact host key.

When BIN is eligible, its rows can arrive in any order, including
infinity first. Ignore invalid rows before checking for duplicates.
Two or more valid rows for one distance disable only that distance,
even when their values agree. Other valid distances remain available.
The [round 48 checks](../../penf_snap_integration/ROUND-48.md) exercise
these rules with the same lens identity in both sources.

The [host selector](calibration_file.py) distinguishes ignored or absent input
(`None`), rejection (`REJECTED`) and a tuple of seven slots. Pass
`data=None` only for a missing file. Empty bytes are ignored as a framing error.
`sd_profile` maps a rejection to an empty `LensProfile` with the
non-selectable source `REJECTED_SD`. Include every non-`None` profile
in the mount. Filtering by row count would discard the veto. The
source check rejects this marker before either candidate can win.
An accepted record carries source `SD`, including a valid empty one.
The host key is the 16-byte identity in hex. A non-binary identity
stops loading before a key can be formed. No mapping from real
lens descriptors to those bytes has been established. The
[mount lookup](../snap_focus_calibration.py) resolves the source for
each identity. The [tests](test_evidence.py) exercise both input orders.
With a synthetic 1 m minimum, zero rows or only 0.3 and 0.5 m leave the
seven-row BIN mask at `0x7f`. Adding 1 m selects SD with mask `0x04`.
Duplicating 0.3 m in SD alongside a usable 2 m row yields `(None, {})`
and mask `0x00`. The [file cases](file_cases.py) also cover a damaged
record before or after a match, closed intervals sharing one endpoint,
and corruption below the minimum. The [Fn1 comparison](../../penf_snap_integration/CONTRACT-ORACLE.md#round-forty-seven)
checks all 75 inputs through both virtual adapters, including 22
file-level faults with and without BIN.

Show **SNAP TEST** on both status displays and **TEST** on the AF/MF
row and Fn2 strip while SD is in use. Without a usable profile, Fn1
shows **Lens not supported**. A grey confirmation leaves the last
accepted preference and its store untouched. On card or profile change,
retire the request and its evidence. A subsequent BIN selection needs
new clearance and an explicit request. Never switch tables mid-attempt.
The host tests use synthetic bytes. No card reader, setting
write, installation or physical calibration is authorised here.

### Owner workflow for a later lens

**D + P.** The following is a future validation plan. It does not authorize
a camera test, motion, firmware generation or installation.

1. Follow the [BIN roadmap](../../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera).
   Once the 17 mm passes on camera, review the Lumix 14 mm II for the
   second BIN slot, then the 25 mm for SD testing. For each
   lens, establish exact identity, safe limits and independent feedback
   first. Adapt the [printable chart plan](../physical/TEST-PLAN.md)
   to that lens. Its current approvals and assumptions are specific to
   the 17 mm. Prepare a private candidate file offline from measured
   data. Never populate missing presets with guesses.
2. With separate approvals, use the seven charts at actual scale,
   verify the ruler, measure from the sensor plane and take independent
   optical references. Repeat from both directions where meaningful.
   Qualify infinity separately. Any physically impossible or unresolved
   approach blocks promotion. Compare pulses, motion, stop, actual copy
   and exposure timing with the [measurement review](../physical/READING-RESULTS.md).
3. Recompute the CRC for experimental records on the computer after each
   adjustment. Start a new mount and selection. Freeze the final candidate
   and check all seven windows against held-out shots in another session,
   including remount and power cycles. Do not tune against the held-out
   results. Record shared pulses for information. Each shot must pass
   its selected window. Reject uncertain attribution, unsafe motion,
   stale replies or optical disagreement.
4. Archive measurements, file digest, lens scope and signed-off criteria.
   For lenses on the BIN roadmap, promote the exact approved values to
   the immutable table in the next planned BIN. Batch lenses where possible.
   The 45 mm f/1.8 can only use an experimental SD profile (**SNAP TEST**).
   Retain the SD loader only while more experimental identities are
   needed. Removing it in a later production build saves space but ends
   card-based tuning for that build.
5. Subject to [physical validation and recovery review](../SF-012.md),
   separately approve the new build and reflash. Record model, build
   hash, installation, boot, optical and failure results, stock AF and HSL
   regressions and limits in the required [firsthand report](../../../CONTRIBUTING.md#hardware-testing-for-firmware-patches).
   Check the promoted identity with no file and with a stale conflicting
   file. Then delete the retired file from the card on the computer, or
   issue a new one for the remaining experimental lenses.

### Space estimate

**S + host measurement.** The [section audit](../../penf_snap_integration/variants/README.md#can-the-controller-fit-on-stock)
uses 64-byte margins and inward 16-byte alignment. We rerun its section
calculation with HSL ranges and measure the [current isolated controller](../../penf_snap_integration/CONTROLLER.md)
in memory. The older 1,819-byte figure is obsolete for this tree.
The controller is 2,526 bytes. Section 8's studied interior
`0x6115b060..0x6115b7c0` is 1,888 bytes, already **638 bytes short**.
These intervals are not approved placements.

**D.** Two planning scenarios use the [local emitter](../../penf_snap_integration/mn103.py)
sizes of 11–15 bytes per field comparison with branch, 5–9 per assignment,
and 5–7 per near/far call from the stock call convention. Counts below
are estimates for loop-based code, not instruction counts measured from
a compiled reader. Extra bytes allow for address arithmetic, loops,
prologues, exits and a small CRC routine in the parser.

| Added function | Checks | Stores | Calls | Extra bytes | Estimated bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fixed path, gating, request, completion, invalidation | 12–24 | 10–20 | 6–12 | 60–120 | 272–744 |
| Framing, CRC, identity, conflicts, interval validation | 22–36 | 12–24 | 4–8 | 130–270 | 452–1,082 |

Allow **724–1,826 additional code bytes**, or **3,250–4,352** with the
controller, before task integration,
UI, adapters, linkage and literals. A packed built-in table adds 44 bytes
per identity before its envelope, 176 for four. The staging buffer alone
requires at least 512 bytes of suitably aligned RAM for this path, plus
private validated state, allocations and stack. The controller's 108-byte
state and 80-byte event are separate. These estimates are neither hard
bounds nor proof that RAM is available. The [round 60 SD option A budget](../../penf_snap_integration/code_space/README.md#one-to-four-built-in-lenses)
includes the compact controller. After estimates it leaves 452 bytes
overall with one BIN record and 408 with the planned two. Both leave
16 bytes in section 5.
No space is qualified. Check joint residency,
relocations, DMA, aliases, load order and competing HSL use under
[the placement policy](../../../docs/safety/CODE_SPACE.md) before considering
a build. No new location is proposed.

## Reproduction and limits

From the [round forty-eight](../../penf_snap_integration/ROUND-48.md) tree, run the
first command with Python 3.12 and the saved evidence only. For the second,
supply all four [decoded components](../../../REPRODUCING.md), the
[pinned engine](../penf-build-verified.json) and Pillow for the existing
Workspace helper import. Omit `--compare` to print the JSON to stdout.

```sh
python3 -B -S research/penf_snap_focus/calibration_loading/test_evidence.py -v
python3 -B research/penf_snap_focus/calibration_loading/probe.py --compare
python3 -B tools/penf_disasm.py --refs 0x605926dc
python3 -B tools/penf_disasm.py --refs 0x6007561f
```

[The probe](probe.py) records half-open window hashes, static counts and
bounded native outcomes. It uses synthetic callers, stack, objects, task
responses and RAM aliases. Unknown accesses, unexpected stops and budgets
fail the run. The backing copy reuses the [stock relocation](../../penf_snap_integration/stock_inputs.py)
from `0x6115e68e` to `0x4700148e`. The reference searches are raw candidates.
No standalone disassembler, camera checkpoint, network or installation is
required. See the [decode manifest](../firmware-decode-manifest.json) and
[results](evidence.json) for all component identities. Principal SHA-256
values follow.

| Input | SHA-256 |
| --- | --- |
| Stock container, manifest provenance | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Main 0100 at `0x60021020` | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| Resource 0106 | `be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |

Offline CI runs the saved-evidence tests separately. The current focus
and integration checks also pass with the revised distance order.

```sh
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

To check the individual native comparisons without modifying a baseline,
run the following from the root with pipeline failure propagation enabled.

```sh
set -eo pipefail
repo_dir=$PWD
cd research/penf_snap_focus
python3 -B -S ../penf_snap_integration/afl_assignments/test_evidence.py -v
python3 -B check_focus_landmarks.py "$repo_dir/analysis/penf_3.1/00_0100_403a0020.decoded.bin"
PYTHONPATH="$repo_dir/tools" python3 -B check_focus_native.py | cmp - focus-native-results.json
python3 -B -S deferred_switches/probe.py --compare
python3 -B -S fn_release/probe.py --compare
```
