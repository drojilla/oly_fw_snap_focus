# First release study · Snap Focus on stock PEN-F 3101

**Pursue A first, with Snap alone on Olympus PEN-F E122 3.1 build 3101.**
The focus model works without the HSL extension. If Snap can display its
status with unchanged stock resources, change only main and pair it with
an exact stock main restore. Start from known stock components and settings.
The UI, code placement, camera adapter and physical focus contract are
unresolved. **Neither a build nor a hardware trial is qualified.**

The original study uses base `2167ceb37a21810ec7debdb7125cd06db605160c`.
The [round nine controller](../PLAN.md#round-nine-digest-changes) changes
the [size comparison](#can-the-controller-fit-on-stock) below.
All ranges are half-open. Addresses refer to the main CPU mapping unless
labelled otherwise. No package construction, new native probe, device I/O
or firmware change took place.

## Why the first release ships without HSL

On 2026-12-21 the owner chose to focus this project on Snap. The HSL
extension changes only COLOR profiles and adds nothing for MONO users.
Before returning from HSL to stock, every saved COLOR saturation value
must be [within −5…+5](#starting-state-and-saturation), including bank copies.

HSL changes 5,145 main bytes. Against the [7,232 fragmented bytes under
study](#can-the-controller-fit-on-stock), that leaves roughly 2,100 bytes
for a controller of about 1,900 bytes plus hooks of unknown size. This
rough comparison counts changed bytes. The [layout audit](evidence.json)
counts only overlapping spans and leaves 2,416 bytes in separate gaps.
The controller already exceeds the largest gap. Snap plus HSL is unlikely
to fit without more space.

The [two shared sites](#deferred-b--known-and-unresolved-conflicts) are
`0x602f0c52` (settings commit) and `0x609a4668` (getter slot). Both need
review before combining the features. No HSL variant is planned. It would
need its own code-space study first.

## What A needs

Stock [COLOR](../../../docs/color/MODES.md) already processes hue, saturation
and lightness coefficients. A leaves that pipeline, the stock saturation
editor and the three COLOR profiles intact. Here HSL means the separate
[alpha-20261017 extension](../../../patches/hsl/pen-f/README.md).

| Dependency under review | Needed by A? | Replacement or work still required |
| --- | --- | --- |
| HSL hooks and displaced stock instructions | No | Start from the exact stock image. Leave the original calls, returns and tables in place. Select independent Snap sites only after proving control flow and input ownership. |
| HSL image, capture, RAW and ORF helpers | No | Use the stock focus and shooting paths. Keep shutter and exposure under stock control. Snap needs its own observation of motion, completion and loss of focus ownership through exposure. |
| HSL placement, section-3 guard, scratch and transport rows | No | Snap needs independently qualified executable storage, writable state, event lifetime and stack space. Use the stock section map and check residency for every caller. |
| HSL wheel, DELETE gesture, editor dispatch, drawing adapters | No | Use opt-in photo controls and a separate Live View status. Give the stock COLOR editor its keys and preserve its drawing state. The proposed setup screen has no firmware binding. |
| Value bitmap and modified OSD | No | Retain Vivid. Reuse verified stock glyphs and drawing services with an independent label if feasible. Reassess the component list if new resources prove necessary. |
| Extended saturation schema, H/L cells, publication and backup | No | Keep the selection volatile. Use a fresh default after power loss. Leave settings, reset, bank, Wi-Fi and backup paths alone. |
| HSL assembly, linker scripts, bitmap encoder or release builder | No | The isolated controller uses [its own emitter](../mn103.py). A future A build needs its own manifest, exact input and output checks and restore identity. Only the generic container conventions and tools are common. |
| HSL files in today's test suite | Yes for the full regression suite only | Preserve the historical comparison. The separate [model check](check_model.py) runs without reading HSL sources or their reproduction record. |

### Evidence for separation

* **Model.** [check_model.py](check_model.py) installs a process-local Python
  audit hook before importing the lab. It rejects attempts to open files
  under `patches/hsl` or read `hsl-reproduction.json` and blocks
  `subprocess.Popen`. The
  controller function hash, Python decisions (535 scenarios, 7,113 events),
  routing, demo and 123 frame records match the respective
  [offline digests](../integration-evidence.json). For each preset a synthetic
  confirmation precedes a restart with the same record and a comparison with
  a fresh body. Only the former remembers the selection. Both lose confirmation,
  assignment and lens identity. This checks Python file
  dependencies and decisions. No native instructions or screen paints run here.
* **Existing modeled execution.** [SF-013](../BOUNDARIES.md) uses stock
  routines with injected queues, registers and callbacks. The
  [isolated controller](../CONTROLLER.md) runs separately on GNU MN10300
  with synthetic memory. The host supplies the handoffs. The integration
  runner also [pins 24 HSL files](../evidence.py) and compares selected
  descriptors in another fixture. Its checks exercise no combined firmware.
* **Static.** [patch.json](../../../patches/hsl/pen-f/patch.json) declares
  153 main spans (54 assembly sections and 99 data edits) covering 5,497
  bytes. Reserve entire spans when comparing layouts. The
  [recorded release](../../penf_snap_focus/hsl-reproduction.json) changed
  5,145 individual main bytes. A requires none of those edits.

For example, the HSL [COLOR hook](../../../patches/hsl/pen-f/src/image_parameters/image_parameters.s)
at `0x604f7506` replays the builder at `0x604f7272` and rejoins at
`0x604f750b`. The [settings adapter](../../../patches/hsl/pen-f/src/editor_storage/settings_lifecycle.s)
at `0x602b9f10` replays the reset call before publishing H/L. The
[editor](../../../patches/hsl/pen-f/src/editor_storage/editor.s) preserves
the dispatcher fallback from `0x60bcba63` to `0x60bcba68`. A leaves all
three original sites untouched. The [linker symbols](../../../patches/hsl/pen-f/src/editor_storage/layout.ld)
include both stock addresses and extension-private labels. They confer
no calling contract on Snap. Likewise the relocated copy used in
[SF-006](../../penf_snap_focus/SF-006.md#wait-and-notification) comes from
stock main even though its fixture refers to a COLOR research tool.

### Independent integration work

| Stock observation | What A still has to establish |
| --- | --- |
| [Input translation](../BOUNDARIES.md#inputs) at `0x6075dd64` and [release forwarding](../../penf_snap_focus/fn_release/README.md) to the call boundary at `0x606b9403` | Identify the active still-photo callback, physical sources, assignments and press owner. Fn1 and Fn2 are proposals. Reject conflicting bindings. Match releases to presses across context changes. Leave arrows, dials, Menu and OK alone outside explicit Snap setup. |
| [MF switch and setting](../COEXISTENCE.md#mf-switch-and-setting) at `0x60b9fc11` reads switch state and setting 599 | A mismatch can reach shutter, AFL or movie operations. Physical clutch mapping and a safe mode setter remain open. Qualify MF entry and restoration from S-AF, C-AF, MF, S-AF+MF and C-AF+TR. Let a new destination mode win on takeover. |
| [Positioning](../BOUNDARIES.md#positioning) reaches the A3 builder at `0x6017bc8b` and D1 builder at `0x60180505` | Establish a legitimate application caller, lens limits, synchronization, actual copy evidence, timebase and cancellation. The diagnostic command and worker interiors are observation points. No API or hook has been approved. |
| [Live View](../../penf_snap_focus/RENDERING.md#refresh-proposal) finishes its viewer callback loop at `0x60cb7e3b` | Prove independent control allocation, layout, redraw, hide and idle wakeup on both surfaces, including panels 10 and 13. Preserve the focus icon, magnification child `0x19`, MF assist and stock warnings. A browser replay cannot establish panel ownership. |

Keep the [confirmation sequence](../../penf_snap_focus/SF-008.md#confirmation)
for each lens session and attempt. Require A3 success, a strictly later
independent stop, then a fresh D1/AD activation, four verified bytes copied
while live, successful delivery and an in-tolerance pulse before the deadline.
Neither a returned distance nor a successful wait proves arrival. Revoke
on conflicting movement, loss of clearance or ownership, stale evidence
that contradicts confirmation, or expiry while pending. A retry gets a new
identity and retains the original deadline. Unknown lens, stop or calibration
means no Ready.

For controls, treat the lab's `hsl` context as a test of yielding to another
editor. In [Body.enter](../body.py) it cancels a draft and disables Snap.
[Routing](../routing.py) also uses that name for pass-through and restart.
For A, test a real **stock COLOR** transition, including a held key, and
require fresh explicit activation after exit. Preserve unrelated menu
actions. The proposed AF/MF submenu and sixth Super Control Panel mode
in the [UI study](../../../docs/focus/pen-f/SNAP_UI_DESIGN.md) have no
allocated entry or setting. Neither is required to prove the focus engine.

Keep the Snap preference, previous mode, attempt, confirmation and calibration
association out of firmware settings. [DistanceStore](../body.py) surviving
a simulated restart depends on retaining the same Python object. With no
qualified persistence, propose **off, 2 m, unassigned** for a fresh A start.
The [storage survey](../../penf_snap_focus/STORAGE.md) leaves Mode key
`0x83b4` unowned by Snap and shows a stock writer for the alternate of ID 19.
Keep both parts of IDs 931–966 untouched even on A. Part 0 holds saturation.
Stock bank copies carry part 1, which can retain prior H/L data. No reuse of
the extension's `PENF_HSL_V1` [backup record](../../../docs/protocols/pen-f/SETTINGS_BACKUP.md)
or assumption that reinstalling firmware resets settings is justified.

## Can the controller fit on stock?

The [static audit](audit.py) reads eight 12-byte descriptors from
`0x60026d7c`, checks each source and destination against the
[main mapping](../../../docs/format/pen-f/ADDRESS_SPACES.md) and uses the
independently listed [section ends](../../../tools/penf_preset_startup_audit.py).
It counts trailing FF bytes **inside each load**. For consistency with
[the existing audit](../../../tools/penf_code_space_audit.py), consider
suffixes of at least 256 bytes, leave 64 bytes on either side and align
the interior inward to 16 bytes. These margins are a comparison convention.
They establish no safety distance.

| Section | Loaded end | FF bytes | Interior for study on A | Bytes |
| ---: | --- | ---: | --- | ---: |
| 1 | `0x601cb000` | 1,532 | `0x601caa50..0x601cafc0` | 1,392 |
| 2 | `0x60428000` | 976 | `0x60427c70..0x60427fc0` | 848 |
| 3 | `0x6069b800` | 1,428 | `0x6069b2b0..0x6069b7c0` | 1,296 |
| 4 | `0x60a50000` | 404 | `0x60a4feb0..0x60a4ffc0` | 272 |
| 5 | `0x60fdc800` | 1,380 | `0x60fdc2e0..0x60fdc7c0` | 1,248 |
| 6 | `0x610f2000` | 428 | `0x610f1ea0..0x610f1fc0` | 288 |
| 7 | `0x61100000` | 0 | Empty extent in this map | 0 |
| 8 | `0x6115b800` | 2,028 | `0x6115b060..0x6115b7c0` | 1,888 |

**None of these interiors fits the current 1,918-byte isolated function.**
The largest, section 8, falls short by 30 bytes before any adapter.
The [integration report](../integration-evidence.json) records the function
size, 72-byte event and 92-byte state under `offline.controller`. The
[original test](test_evidence.py) checks the historical 1,819-byte function
at `2167ceb`, which left 69 bytes in section 8. The
[space audit](../../../tools/penf_code_space_audit.py) flags its later load.
The 7,232 bytes in the table are fragmented. Code for
hooks, adapters, labels and guards has no measured size yet. Recompute the
budget after any controller change. Section 3 has stronger
[initializer evidence](../../../docs/safety/CODE_SPACE.md), including
eleven initializers and the suffix from `0x6069b26c`, but even its full
suffix is too small. HSL's presence or absence cannot solve that constraint.

Before selecting any location, follow [CODE_SPACE](../../../docs/safety/CODE_SPACE.md)
and [validation](../../../docs/safety/VALIDATION.md).

1. Verify table bounds, constructors, references, runtime users, aliases,
   other cores and DMA. Prove load, execution and reload with modeled
   storage. Check residency at input, lens callback, timeout, capture,
   wake and shutdown. [Copy completion precedes initialization](../../../docs/boot/pen-f/FUNCTION_MAP.md#section-loading-and-cross-core-transport).
   The section-3 mask used in the HSL editor cannot establish section-8
   readiness. An unavailable target must leave stock in control.
2. Pin each new preimage and instruction boundary, incoming branches,
   displaced operations and rejoin. Prove register saves, flags, MDR,
   loop registers, frame, natural alignment and worst-case stack use.
   The HSL UI restart on misaligned data is a physical caution.
3. Qualify separate RAM, initialization and serialization. A reload must
   never resurrect a request or admit a callback from a previous mount.
   The simulator addresses in [SF-014](../CONTROLLER.md#call-and-records)
   have no allocation on the camera. No loader, boot or calibration change
   is proposed.

## Installation and restoration for A

The first choice is an unchanged stock OSD. [Stock resources](../../../docs/tooling/pen-f/RESOURCES.md)
include fonts, bitmap letters and a text formatter at `0x60bc1fbf`.
Qualify a bounded label with separately owned data in main, correct
alignment, layers, glyphs, clipping and translations. The
[34-language study](../afl_assignments/NOTICE.md#what-the-resources-establish)
found no U+221E in the inspected indexes. Verify an alternative such as
a reviewed short infinity label before offering that preset. No stock
string, bitmap or panel slot has been assigned to Snap.

| Future A scope | Install contents | Matching stock-restore BIN | Bytes per file |
| --- | --- | --- | ---: |
| Stock OSD, preferred | Complete modified main `0100` | Exact original wrapped `0100` from the pinned stock file | 21,364,736 |
| Only if Snap needs OSD edits | Complete modified `0100` and `0101` | Exact original wrapped `0100` and `0101` together | 44,433,408 |

These are [component lengths](../../../docs/format/CONTAINERS.md#partial-component-update-files)
with 32-byte headers and 32-byte trailers. The logical header addresses
are `0x403a0000` and `0x41800000`. Omit `0106` and `0102` in both designs.
No boot image, settings payload or calibration data belongs in either.
Keep install and restore clearly separated with independent SHA-256
identities and an explicit starting-state requirement. The SD filename
and displayed version cannot identify contents.

* **Future verification.** The [HSL builder](../../../patches/hsl/pen-f/build.py)
  requires every declared edit, Value and the exact released package
  hashes. Leave it intact. Use a separate A definition with the same
  strict input, preimage, non-overlap, size, metadata, checksum, decoded
  diff and round-trip checks. Independently compare the restore to the
  untouched original component extent(s). Verify both files' hashes and
  document them before testing. The stock main-only **file** hash remains
  unverified here. Neither the decoded main hash nor the HSL manifest's
  `main_only_sha256` identifies an established A restore.
* **Two-component reference.** The existing stock main + OSD restore has
  SHA-256 `e13f9813d01d15441082ed907966aec54356d70ba0f75ae9b6c2b259ff01f26a`.
  This is the expected identity only for the same two untouched components
  in the same order. No A install hash exists.
* **Recovery limits.** [Existing updater evidence](../../../docs/boot/pen-f/RECOVERY.md)
  and the [preflight source](../../../tools/penf_repack_preflight.py)
  cover same-version main-only acceptance and stock restoration with
  modeled calls. Stale checksums can fail before writes. An included main
  still rewrites 163 erase units of 128 KiB. [Reviewed combined writes](../../../docs/tooling/pen-f/RESOURCES.md#resource-loading-and-checksums)
  process OSD first. Validation cannot make the write atomic. Some wrappers
  discard lower errors. Physical HSL restores cover specific states only.
  The physical SD entry remains incompletely traced, with no established
  independent rescue or automatic rollback. A restore file can only help
  if a suitable updater still runs.

### Starting state and saturation

| Transition | Conditions and implications |
| --- | --- |
| Known stock 3101 → A → stock | No new saturation restriction from A. It keeps the stock −5…+5 range. Main-only restore suffices for component coverage if OSD was stock throughout. Check retained settings separately. |
| HSL or future B → A or stock | Before leaving extended-range firmware, ensure every stored COLOR saturation is within −5…+5. Account for all 12 sectors of COLOR1–3 in Current and C1–C4, including paired recall data. A main-only file leaves the Value graphic behind. For first A tests use a verified stock main **and** OSD baseline. |
| A → future B | No range contraction if A began with stock-compatible settings. A later combined release would need its own main and OSD and separate transition tests. |
| Unknown prior changes or unverifiable saved values | Exclude from the first A trial. A version label or a main-only restore cannot establish clean resources or settings. |

[Extended-range integration](../../../docs/color/pen-f/HSL_TABLES.md#extended-range-integration)
warns that reinstalling stock does not automatically reset settings. The conservative
coverage above follows the [nine-bank layout](../../../docs/color/pen-f/SETTINGS_STORAGE.md).
The limit concerns saturation. There is no evidence here of automatic
H/L erasure, a requirement to zero H/L, or safe cross-import of extended
backups. The [release README](../../../patches/hsl/pen-f/README.md)
points outside this checkout for installation instructions. No
`INSTALLATION` file is tracked at the base revision. Cross-check the
original notes before publishing transition instructions. No transition
in this table was performed or approved.

## Physical acceptance for A

This is a proposed minimum test plan after separate approval and recovery
review. Every row is open. Start with the [SF-012 stock baseline](../../penf_snap_focus/physical/TEST-PLAN.md)
on the first-generation M.Zuiko Digital 17 mm f/1.8. Record body and lens
versions, establish the reference with magnified focus and keep transport
observations separate from the optical measurements.

| Area | Evidence required for A |
| --- | --- |
| Identity and boot | Record the original components and settings, exact A file and restore identities. Verify installation, clean boot, restart and wake. Snap defaults off. Check ordinary use before activating it. |
| Repeatable focus | Test 1, 1.5, 2, 2.5, 3.5 and 5 m from both directions with measured references. Qualify infinity separately. Repeat across power cycles and remounts. Correlate each exposure with the same attempt, stop and live reply. Check optical tolerance, repeatability, no AF search and no query-induced movement. Exclude unqualified distances. |
| Invalid evidence | Check unsupported lens, uncertain clutch, ring takeover, removal, same-lens remount, movement after confirmation, failed query, timeout and reselection. Include stale, partial and late replies in bounded negative tests. Require loss of Ready and fresh acquisition before it returns. Record any cases that could only be modeled. |
| Shooting and ownership | Compare all five starting focus modes with Snap off, active and disabled. Check both shutter stages, AEL hold/toggle, AFL, target-AF remaps, held and orphan releases and conflicting Fn assignments against the [proposed rules](../afl_assignments/SPEC.md). Keep genuine exposure lock and stock shutter actions. A possible AF start or escaped AFL revokes confirmation. |
| Context and display | Test LCD and EVF changes, MF assist, INFO layouts, distance, pending, timeout, error and clear states. Verify supported languages and infinity display. Exercise menus, editor entry, mode dial, C1–C4, Myset, movie, playback and sleep. Check early withdrawal and no automatic reactivation. |
| Stock regressions | Check COLOR1–3, all sectors, ALL, ±5 endpoints, held OK reset, Vivid bitmap, dials, bank registration/recall, ordinary stills, JPEG/ORF, RAW development and movie operation. Compare settings and representative images with the stock control. No extended H/S/L editing is expected. |
| Return to stock | Verify the matched restore from a functioning A state. Record reboot, normal AF/MF and shutter, stock display and COLOR, retained settings and absence of Snap. Bound the claim to the exact starting state tested. |

[CONTRIBUTING](../../../CONTRIBUTING.md#hardware-testing-for-firmware-patches)
requires a firsthand report before merging or publishing any flashable
change, including source-only definitions that produce one. Identify the
camera and base version/build, exact tested build or firmware SHA-256,
successful installation **and** boot, feature behavior actually checked,
results, known problems and test limits. Photos or video are optional.
Record the restore result separately. A stock baseline, HSL report, successful
boot alone or emulator output cannot qualify Snap.

## Documentation changes for the first release

Keep historical results and source pins. Update scope and acceptance as follows.

| Document | Clarification for A |
| --- | --- |
| [Status](../../penf_snap_focus/SNAP-FOCUS-STATUS.md) | Keep SF-004 as historical HSL reproduction. In the interface checklist specify stock AF/MF, COLOR, banks and stock restore for A. Keep the exclusion of H/L storage. Defer combined testing. |
| [Coexistence](../COEXISTENCE.md) | Retain stock mode, release, COLOR, bank and capture results. Scope “only intersecting fields” to the original 218 windows. Label the descriptor swap and H/L witnesses as compatibility controls. The 55 isolated calls do not exercise firmware saves. |
| [Plan](../PLAN.md) | Keep SF-013–017 as completed offline work. Distinguish the SF-015 preview, SF-016 virtual preference and SF-017 regression inputs from the pending stock UI, volatile start, residency, restore and physical acceptance work. |
| [Interface](../../penf_snap_focus/SF-011.md), [lab](../README.md) and [UI study](../../../docs/focus/pen-f/SNAP_UI_DESIGN.md) | Describe the stock editor handoff, opt-in bindings and cold start. Keep model restart with a supplied record separate from power loss. Mark setup and panel controls as proposals. |
| [SF-012](../../penf_snap_focus/SF-012.md), [specification](../../../SPEC.md) and [roadmap](../../../ROADMAP.md) | Set the first target to stock 3101 plus Snap. Replace the first release's HSL settings test with stock COLOR and restore tests. Preserve the upstream extension and track combined qualification separately. |

### Proposed index lines

The [closing update](../PLAN.md#closing-digest-changes) incorporated these
suggestions into the shared indexes. Paths are relative to each destination.

`research/penf_snap_focus/SNAP-FOCUS-STATUS.md` under Proposed interface and persistence

```md
- [First release scope](../penf_snap_integration/variants/README.md) targets stock 3101 plus Snap alone. Verify stock COLOR, AF/MF, banks and restoration.
```

`research/penf_snap_focus/OFFLINE-PLAN.md` in Follow-up verification

```md
| SF-011 | [Stock-only design](../penf_snap_integration/variants/README.md) checks model independence from HSL and section sizes. Residency and panel ownership remain open. |
```

`research/penf_snap_focus/README.md` below the topic links

```md
- [Snap on stock 3101, component scope and physical acceptance](../penf_snap_integration/variants/README.md)
```

`RESEARCH.md` below the status link

```md
- [PEN-F 3101 Snap without HSL](research/penf_snap_integration/variants/README.md) covers stock dependencies, placement limits and restore scope.
```

`ROADMAP.md` before SF-012

```md
- [ ] Qualify [Snap on stock 3101](research/penf_snap_integration/variants/README.md) first, including its matching stock restore. Defer combined HSL testing.
```

`research/penf_snap_integration/PLAN.md` below the phase table

```md
[The first Snap target](variants/README.md) uses stock COLOR. HSL remains a regression reference for SF-017.
```

## Deferred B · known and unresolved conflicts

No Snap write sites have been assigned. A shared observation window alone
cannot establish a conflicting patch. The [static audit](evidence.json)
compares seven supplements (415 window records, including repeats) in
addition to the original [SF-017 comparison](../coexist.py).

| Shared surface | Evidence and remaining risk |
| --- | --- |
| Main code and RAM | HSL occupies parts of sections 1–5, including `0x6069b2b0..0x6069b38c` for the extension, transport rows at `0x6069b590..0x6069b7ac` and axis at `0x6069b7b8`. Protect their uncached aliases too. The largest remaining gap in section 3's audited interior is 16 bytes. Joint residency, stack and concurrency are unproved. |
| Settings and callbacks | SF-017 found 72 pointer/length fields for IDs 931–966 among 130 focus, 19 input and 69 mode/capture windows. Preserve both parts and HSL publication. The supplements add three intersections at two sites. [Stock coexistence](../coexistence_stock/probe.py) includes `0x602f0c52..0x602f0c58` in its broad mode window, but its publication test stops at `0x602f0bc0`. It and [lock/language fixtures](../afl_assignments/probe.py) include `0x609a4668..0x609a466c` (slot +8, stock `0x607359ef`). HSL redirects this getter and falls back outside COLOR. Recheck actual dispatch and commit timing. |
| UI and components | Preserve HSL's `0x60bcba63` dispatch, [GUI DELETE](../../../tools/penf_color_controls_probe.py) `0x9016`, paint pointer `0x60e04828`, COLOR controls and bitmap 4222 in OSD bank 69 at decoded offset `0x1287a78..0x1287e2c`. Full HSL requires main + OSD and a stock pair for restore. No control, layer or resource is known free. |

Any future B needs its own build identity, full Snap tests and firsthand
report, plus nonzero H/S/L edits through ±7, Value, bank persistence and
reset, capture, RAW, ORF, settings backup, Wi-Fi and downgrade checks.

## Reproduction

From the repository root, use Python 3.12. The first four commands use
repository inputs only, with Node for the integration preview.

```sh
python3 -B -S research/penf_snap_integration/variants/test_evidence.py -v
python3 -B -S research/penf_snap_integration/variants/check_model.py
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
```

The static comparison needs decoded stock main and OSD. It hashes each
normalized window list using sorted-key Python JSON and checks each
window's preimage. The remaining comparisons use existing bounded probes
with the [pinned GNU engine](../../penf_snap_focus/penf-build-verified.json)
and local decoded inputs, including `0106` for the supplemental probes.

```sh
python3 -B -S research/penf_snap_integration/variants/audit.py --compare
python3 -B research/penf_snap_integration/verify.py --native
python3 -B -S research/penf_snap_integration/coexistence_stock/probe.py --compare
python3 -B -S research/penf_snap_integration/afl_assignments/probe.py --compare
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

| Input | SHA-256 |
| --- | --- |
| Stock 3101 container, [recorded provenance](../../penf_snap_focus/firmware-decode-manifest.json) | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Decoded main `0100`, CPU base `0x60021020` | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| Decoded OSD `0101` | `e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e` |
| Decoded `0106` | `be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d` |
| HSL `patch.json` | `954d4004dfc6f57a3ca938a7e1b6c91c6d41af449c6ede73a9ecdbf5ccd32749` |
| Integration evidence at the base revision | `55718ed7f548c086508abded91ade7b1c46f584416241a086580f8675a43ff55` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
