# External evidence for Snap Focus on PEN-F 3101

**Keep every physical question open.** A PEN-F project reports that it displayed
lens distance and loaded a file from SD on a modified 3101. The clearest
live-view drive report used an E-PM2 and a 17 mm **f/2.8**. Our target is
the first-generation 17 mm **f/1.8** with a sliding ring. Neither report
qualifies a preset, a hook, a storage area or a recovery procedure here.
[Phases 0–2](physical/TEST-PLAN.md) stay on stock firmware.

## Sources and evidence limits

The comparison uses local snapshots. Each repository link fixes the revision returned
by `git -C "$clone" rev-parse HEAD`. Check the URL with
`git -C "$clone" remote get-url origin` and the license in the root `LICENSE`.
The licenses below cover original contributions. Third-party material and
vendor firmware retain their own terms.

| Key | Repository and revision | License | Evidence used |
| --- | --- | --- | --- |
| C | [Jezzman12/caduceus-penf](https://github.com/Jezzman12/caduceus-penf/tree/45f711aafdf13d996f4afaa34d7de3277caf4647) · `45f711aafdf13d996f4afaa34d7de3277caf4647` | Apache-2.0 | PEN-F E122 3.1 build 3101, modified. [Release claims](https://github.com/Jezzman12/caduceus-penf/blob/45f711aafdf13d996f4afaa34d7de3277caf4647/README.md), [CRT sources](https://github.com/Jezzman12/caduceus-penf/tree/45f711aafdf13d996f4afaa34d7de3277caf4647/patches/caduceus_crt), [roadmap](https://github.com/Jezzman12/caduceus-penf/blob/45f711aafdf13d996f4afaa34d7de3277caf4647/PORTING_ROADMAP.md), [builder](https://github.com/Jezzman12/caduceus-penf/blob/45f711aafdf13d996f4afaa34d7de3277caf4647/caduceus.py) and [install guide](https://github.com/Jezzman12/caduceus-penf/blob/45f711aafdf13d996f4afaa34d7de3277caf4647/docs/INSTALL.md). |
| M | [cfu288/EPM2Mod](https://github.com/cfu288/EPM2Mod/tree/eb79866eac0ed1f2f69fdb3d1dfecb0b01fcdb3c) · `eb79866eac0ed1f2f69fdb3d1dfecb0b01fcdb3c` | MIT | E-PM2 1.6. [Snap design and notes](https://github.com/cfu288/EPM2Mod/tree/eb79866eac0ed1f2f69fdb3d1dfecb0b01fcdb3c/experiments/2026-11-28-snap-focus), [lens study](https://github.com/cfu288/EPM2Mod/blob/eb79866eac0ed1f2f69fdb3d1dfecb0b01fcdb3c/experiments/2026-11-15-lens-17mm/NOTES.md), [camera logs](https://github.com/cfu288/EPM2Mod/tree/eb79866eac0ed1f2f69fdb3d1dfecb0b01fcdb3c/docs/camera-log) and [user reports](https://github.com/cfu288/EPM2Mod/blob/eb79866eac0ed1f2f69fdb3d1dfecb0b01fcdb3c/docs/guide/snap-focus.md). |
| I | [Ilia/pen-ep-mods](https://github.com/Ilia/pen-ep-mods/tree/3add2f36403f260405cb98a8dfdec47cfe79816a) · `3add2f36403f260405cb98a8dfdec47cfe79816a` | MIT | E-P1 1.4. [Specs 46 and 75](https://github.com/Ilia/pen-ep-mods/tree/3add2f36403f260405cb98a8dfdec47cfe79816a/docs/specs) and [look files](https://github.com/Ilia/pen-ep-mods/blob/3add2f36403f260405cb98a8dfdec47cfe79816a/docs/look-files.md). |
| P | [cakelesscoder/caduceus-ep7](https://github.com/cakelesscoder/caduceus-ep7/tree/6ca5b4a8ea33475082374ccedc86dfb7e334f06e) · `6ca5b4a8ea33475082374ccedc86dfb7e334f06e` | Apache-2.0 | E-P7 1100. [Firmware guide, section 8](https://github.com/cakelesscoder/caduceus-ep7/blob/6ca5b4a8ea33475082374ccedc86dfb7e334f06e/docs/FIRMWARE_GUIDE.md) and [earlier loader failure](https://github.com/cakelesscoder/caduceus-ep7/blob/6ca5b4a8ea33475082374ccedc86dfb7e334f06e/docs/SD_V2_CRASH.md). |

C calls its v0.6.1-dof HUD and custom looks camera-tested. Its `verify.py`
models file calls and substitutes a lens getter and panel objects in test 18.
Those checks cannot identify which calls ran on hardware. C credits this
project's upstream research. I quotes M's camera results. Neither reuse
counts as an independent replication. M's camera logs are published summaries,
with private raw logs unavailable here.

Our baseline is `a46960cf9f4befa2cfbe567cdda76bb78410e181`. [Input identity](../../REPRODUCING.md)
and the local decode manifest agree on the stock container SHA-256
`77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c`.
The manifest records an identical container round trip. We rechecked
the decoded main SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`.
The [assignment evidence](../penf_snap_integration/afl_assignments/README.md#changing-an-fn-assignment)
also pins decoded 0106 SHA-256
`be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d`.
All local execution results cited below come from earlier, bounded GNU
MN10300 runs with modeled inputs. This review used static reads only.
No external code, simulator, probe, package build or camera operation ran.

## Claim comparison

Each numbered row counts once, including rows that group related symbols.
**36 rows** comprise **8 agrees**, **10 new on 3101**, **15 other body only**
and **3 conflicts**. One conflict concerns a numerical claim. Two concern the
scope of restoration and physical procedures.

### Existing PEN-F evidence

| ID | Classification | External claim | Comparison on the pinned build |
| --- | --- | --- | --- |
| A01 | agrees | C roadmap and `caduceus.py` identify the stock input, main mapping and E122 SD name. | The full file is 87,031,808 bytes. Decoded main is 21,364,672 bytes at CPU base `0x60021020`. [Recovery](../../docs/boot/pen-f/RECOVERY.md) confirms the FAT pattern. A matching filename alone cannot identify the contents. |
| A02 | agrees | C `layout.ld` and `hud_dof_penf.inc` lines 518–523 use `0x6015c8fd` with channel zero and reject a null pointer. | [SF-008](SF-008.md#pointer-stored-in-the-context) and the [getter fixtures](check_focus_status.py) already identify this presence-checked wrapper and `0x60160fb1`. The separate direct wrapper is `0x6015c906`. The alternate channel in the binding fixture does not change the HUD's choice of channel zero. [Pointers can recur](SNAP-FOCUS-STATUS.md#presence-and-session-generation). |
| A03 | agrees | C HUD reads a 32-bit distance at descriptor +12, hides zero and displays `0xffffffff` as infinity. | [SF-007 field map](SF-007.md#timestamp-and-private-state) and [status parser](SF-007.md#live-view-status-and-pulse-counts) put `obj_dst` at full descriptor `+0x0c`. Parser `0x601651c7` scales the reply word by five to mm and maps `0xffff` to −1. [SF-006](SF-006.md#lens-focus-diagnostic-arguments) establishes the request sentinel. The display convention proves neither optical infinity nor freshness. |
| A04 | agrees | C HUD calls the GUI filter, creates a control and follows stock visibility. | The [global prefilter](../../docs/color/pen-f/EDIT_AND_CAPTURE_MAP.md) is `0x60d12112`. The [widget factory inventory](../../provenance/disassembly-windows.json) starts its factory window at `0x60be8d31`. [Visibility](check_focus_rendering.py) includes `0x60bb9bfb` and [the setter path](RENDERING.md#icon-binding-and-paint) uses `0x60cfcb51`. [Panel selection](RENDERING.md#panel-changes) includes both 10 and 13. |
| A05 | agrees | C uses `caduceus_crt.s` lines 128–143 to recognize `0x02000100` as the first shutter stage. | [Controls](../penf_snap_integration/controls.py) and [input boundaries](../penf_snap_integration/BOUNDARIES.md#inputs) map it to logical `0x2c`. The mapped edge establishes no safe time to block the shutter. |
| A06 | agrees | C checks loaded sections, task identity and picture mode before allocating a buffer that it retains on success. | [Loaded mask](../../docs/boot/pen-f/FUNCTION_MAP.md) `0xa1c58404`, [task and allocation boundaries](calibration_loading/sd_reader.py) `0x60031be2`, `0x60023459`, `0x60023498` and [detail getter](../penf_snap_integration/coexistence_stock/README.md#focus-representations-and-aelafl) `0x602f024a` match. These matches leave RAM and task ownership open. |
| A07 | agrees | C release builder pairs an altered main with the original wrapped main. | The [component extent](../../docs/format/CONTAINERS.md#partial-component-update-files) matches our preferred [stock-OSD design](../penf_snap_integration/variants/README.md#installation-and-restoration-for-a). The release digest below remains external. |
| A08 | agrees | C development `build.py` checks an HSL input and reconstructs a stock main plus OSD pair. | Both hashes agree with the [HSL reference](../../patches/hsl/pen-f/README.md). The [variant study](../penf_snap_integration/variants/README.md#starting-state-and-saturation) requires both components when OSD changed. |

### New PEN-F leads and static results

**Third-party hardware observation plus our static check** applies to the
HUD and SD features as a whole. `layout.ld` gives the symbol names.
`hud_dof_penf.inc` (HUD) and `caduceus_crt.s` (SD) show how C uses them.
A new lead may have only weak or negative support. A matching call,
literal or return frame cannot establish the function's full contract.
Addresses refer to the main CPU mapping. `0xf001` is an event ID.

| ID | Classification | C claim | Single-address evidence in stock main |
| --- | --- | --- | --- |
| N01 | new on 3101 | HUD hook before the GUI prefilter, then resume. | At `0x60bb9377` the seven-byte relative call matches the `build.py` site check and targets known `0x60d12112`. The next address is `0x60bb937e`. The [GUI loop inventory](../../provenance/disassembly-windows.json) starts one byte earlier. |
| N02 | new on 3101 | HUD lines 92–122 save the event before filtering and update on `0xf001`. | The 32-bit literal occurs at `0x60d1211a`, inside the [filter window](../../tools/penf_color_controls_probe.py). There are 38 raw matches across main. A periodic source, delivery during idle and timing relative to lens updates remain unproved. |
| N03 | new on 3101 | HUD lines 434–461 take the screen from `0x60be8d1a`, follow +412 and test for panel 10 table `0x60ea892c`. | A call candidate at `0x60bb9401` targets the screen helper. The table address occurs at `0x60c4692b` and `0x60c483df`. Its first five words point into main. This supports a table, leaving its panel number and the +412 field to verify. Our [panel 13 candidate](RENDERING.md#panel-and-child-objects) is a separate path. |
| N04 | new on 3101 | HUD widget creation, child lookup and content setters. | Add-child `0x60bbe712` has a call candidate at `0x60c46a10`. Pointer candidates for create callback `0x60bc0074`, image handle `0x60bfd408` and digit text `0x60bfc1b1` occur at `0x60dce954`, `0x60de4284` and `0x60de3fb8` respectively. Child lookup `0x60bbe7ee` has **no direct reference hit**. A return at `0x60bbe838` fits the proposed 24-byte frame. Its role remains unconfirmed. |
| N05 | new on 3101 | HUD lines 527–568 use `0x601871c7` for focal length in half-mm and `0x605d7363` for aperture conversion. | Call candidates include `0x601872ec` and `0x602be414` respectively. Units and lens coverage remain C's interpretation. Neither helper establishes distance. |
| N06 | new on 3101 | SD event hook before the stock event filter, then resume. | At `0x602ed5fb` the five-byte relative call matches `build.py` and targets `0x602edc04`. Its fall-through is `0x602ed600`. This leaves real task scheduling and half-press latency open. |
| N07 | new on 3101 | SD lines 866–905 compare the current task to manager +172 and accept one of four media states equal to `0xf000`. | Manager address `0x61600c24` has four literal references including `0x606bb816`. Media addresses `0x616022b0`, `0x616022b8`, `0x616022c0`, `0x616022c8` have two each, including `0x606c852e`, `0x606c8526`, `0x606c851e`, `0x606c8516` respectively. These are references to RAM. No value, mount or card generation was observed. |
| N08 | new on 3101 | SD lines 928–1024 use `fopen` `0x60599595`, `fread` `0x60599715` and `fclose` `0x6059959e`. | Calls at `0x6026577c`, `0x602657cb` and `0x60265810` match those targets with frames of 4, 24 and 16 bytes respectively. This is a candidate handle interface distinct from the [combined read](calibration_loading/README.md#running-main-and-task-context). |
| N09 | new on 3101 | C also names `fseek` `0x60599804` and `fwrite` `0x60599615`. | Calls at `0x604a284d` and `0x600781c3` match with 20- and 24-byte frames. These are **source-only** leads. The current reader calls neither. The roadmap's earlier v4 loader mentions seek. No write is proposed. |
| N10 | new on 3101 | C reserves a 16-bit state handle at `0xa1c58406` for the loader and HUD. | **No direct literal hit.** It lies two bytes above the section mask. Stock main cannot attest to boot clearing, padding, alias safety or exclusive ownership by absence of a match. Keep it unallocated for Snap. |

C's SD path opens `C:\PENFMOD\LOOKS.BIN` for reading in CRT mode (detail
111 equals 9). It checks the returned count for a 64-byte PFCR v1 header
and again for 1–39 records of 112 bytes, with a maximum total of 4,432 bytes.
It closes the handle before publishing the allocation. The HUD requires a
valid handle, checks the active panel and follows the shutter widget when
present. A HUD report cannot guarantee refresh in an arbitrary stock mode.

Our [combined reader](calibration_loading/README.md#running-main-and-task-context)
could return 513 for a 512-byte request under modeled success with zero
observed data writes. That result belongs to a different interface. The
new calls justify separate study of actual transfer length, EOF, short
reads, cancellation and ownership. [Calibration policy](calibration_loading/README.md#file-proposal-and-failure-policy)
still excludes shutter-context loading and requires trusted data, a bounded
idle worker and card, request and lens identity. The first 17 mm table
stays built in. There is no qualified SD calibration path.

### Reproducing the static checks

Use the repository root and the [pinned decode](../../REPRODUCING.md).
The following examples show one lookup of each kind. Substitute a target
from N01–N10 for `target`, or the reported site for `site`. The
[reference reader](../../tools/penf_disasm.py) checks the main digest
before listing little-endian word matches and candidate relative calls.
For RAM symbols, the lookup only finds literal references in the file.

```sh
main=analysis/penf_3.1/00_0100_403a0020.decoded.bin
shasum -a 256 "$main"
target=0x60599715
python3 -B tools/penf_disasm.py --refs "$target"
site=0x602657cb
od -An -tx1 -j $((site - 0x60021020)) -N 7 "$main"
od -An -tx4 -j $((0x60ea892c - 0x60021020)) -N 20 "$main"
```

For N02 use `target=0xf001`. For N01 and N06 use the call sites as `site`.
Read up to seven bytes per call. Follow the [MN10300 call convention](../../tools/penf_boot_emulator.py)
in `return_from_model`. Add the signed displacement to the call site
and check the save mask and frame against C. The short form occupies
five bytes. For the unresolved child lookup, inspect the 77 bytes
starting at `0x60bbe7ee` through the candidate return. These checks used
the reference reader and short byte or word reads. A standalone GNU
MN10300 objdump was unavailable. No claim about execution, incoming
branches, code placement or physical reachability follows from the matches.

### Evidence from other bodies and lenses

M section numbers refer to `design.md` unless marked `NOTES.md`.
All settings, command structures, timings and UI codes in the middle
column belong to the cited external body. No addresses transfer.

| ID | Classification | External observation | Implication for PEN-F 3101 |
| --- | --- | --- | --- |
| O01 | other body only | M 2.1, 4 and notes 1–3. Selector 3 (`LENS_FOCUS_MODE_DST_ABS`) accepts mm, divides by five and reserves `0xffffffff` for infinity. Its synthetic 1,000 mm request gives 200. Status words scale back by five. | [SF-006](SF-006.md#lens-focus-diagnostic-arguments) independently establishes selector `0003`, finite A3 units of 5 mm and `0xffff` for infinity. The PEN-F diagnostic reads bare hexadecimal, so token `1000` means 4,096 mm. M's numeric request cannot be copied as diagnostic text. |
| O02 | other body only | M lens study, focus path and conversion tables. In 17 mm **f/2.8** firmware v1.1, A3 reaches a distance handler at lens payload offset `0x3d60` with distance/position conversion. Static analysis and a limited model. | A lens-side conversion is plausible. This supplies no f/1.8 handler, clutch behavior, travel limits, calibration or stop signal for [our lens](SF-009.md). |
| O03 | other body only | M 5.1 summarizes five live-view jumps in three sessions. At 1,000 mm, status was zero and later `obj_dst` was 1,005 mm on the f/2.8. The [first log](https://github.com/cfu288/EPM2Mod/blob/eb79866eac0ed1f2f69fdb3d1dfecb0b01fcdb3c/docs/camera-log/2026-11-28-snap-probe.md) records 3,770 in the callback field. Notes 7 report about 70 ms to the updated reading in probe 2. | Keep ACK, reply field, Live View value and optical arrival separate. [Our A3 results](SF-006.md#actual-copy-and-return-value) and [paired controls](../penf_snap_integration/BOUNDARIES.md#positioning) include stale matches. Neither a 5 mm tolerance nor a 70 ms deadline follows. No sharp 1 m reference was established in those probe logs. |
| O04 | other body only | M notes 5–7 and probe 3 log. Readings 600, 1,005 and 2,310 came from a tape aligned to the camera front at 0.5, 1 and 2 m. The far end varied between −1 and 17,920. GUI aperture lagged until half-press. Setting 3001 tracked the dial and the focal fields included 17 and 34. | Compare signals on one clock. Use [sensor-plane references](physical/TEST-PLAN.md#at-the-tripod) and check each unit independently. M's aperture and focal sources cannot validate C's DoF display or the range of a PEN-F lens. |
| O05 | other body only | M 5.6–5.10. The feature's INF choice requests 100 m. Its check treats a far sentinel specially and permits finite error up to a quarter of target. Simulated failures include no lens and refusal. | This differs from testing the [PEN-F sentinel](SF-008.md#command-preparation). Keep infinity independently unqualified and reject a display refresh or broad percentage as a readiness test. |
| O06 | other body only | M [December 2 log](https://github.com/cfu288/EPM2Mod/blob/eb79866eac0ed1f2f69fdb3d1dfecb0b01fcdb3c/docs/camera-log/2026-12-02-snap-focus.md). At 2 m the f/2.8 gave 2,045 mm and matching EXIF. The 40–150 reported 1,000, 2,010 and 5,065 mm. At 1 m the 45 mm f/1.8 reported 1,010 mm while the owner estimated best focus near 0.76 m. | An accepted readback can disagree materially with a tape observation. Use [independent optical review](physical/READING-RESULTS.md) for each lens, preset and direction. EXIF can repeat the same estimate. |
| O07 | other body only | M guide adds user successes for the first 14–42 and 60 Macro and failures for Lumix 42.5/1.7, 9/1.7, 14–140/3.5–5.6 and 12–35/2.8. The original probes used Olympus glass. | Failure mechanism unknown. [Future lens work](../../ROADMAP.md) includes the Lumix **14/2.5**, absent from this list. Keep unknown identities unavailable. A readable status field cannot establish command support. |
| O08 | other body only | M 2.1, 5.8–5.9. A shared key handler selects the setting. The dispatcher probes a 32-slot hash table keyed by code minus 21. MF code 88 resolves to slot 6. | [PEN-F assignment lookup](../penf_snap_integration/afl_assignments/README.md#from-the-key-to-a-request) has key rows, overrides and action tables. No free slot, hash or handler transfers. |
| O09 | other body only | M 5.8–5.9. Fn setting 47 has 21 codes. The controller list, per-button GUI list, help and displayed value records are separate. Changing controller order alone left the picker unchanged. | On 3101 [Fn1 setting 47 and Fn2 setting 571](../penf_snap_integration/afl_assignments/README.md#changing-an-fn-assignment) share **24** choices in 0106. Even the null choice can reach target AF in another context. Confirm selection, display and effective action independently. |
| O10 | other body only | M 5.9. The emulator accepted a new press code but MF release cleanup expected 88. Fn and MENU then stopped responding. Section 5.10 also modeled a cleared state and AF restoration after failure. | [Fn release delivery](fn_release/README.md) stops at the deferred call `0x606b9403` in the A01 fixture. [Lock releases](../penf_snap_integration/afl_assignments/README.md#press-and-release) can reread a profile. Neither identifies the active photo consumer after wake. |
| O11 | other body only | M 5.2–5.6 and 5.9. The early Fn = MF design gave way to a dedicated Preset MF assignment. Custom Menu A used setting 451 and list 654. A separate distance row defaulted to 2 m. Neighboring records and language text needed review. | [Our setup](../penf_snap_integration/CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu) remains virtual. No row, key, persistent setting or string is free by analogy. [Our first release](../penf_snap_integration/variants/README.md) keeps preferences volatile. |
| O12 | other body only | M 5.11. Build `e7268aa7` left stock MF working but the owner could not find Preset MF. The emulator hid 2319 in ART mode 101, unlike mode 2. It was missing from all 25 rule maps. ART on the camera was inferred from the log. Code 621 followed MF eligibility. Build `1807774c` moved the choice next to Live Guide and the distance row under AF Mode. The later camera log records successful use and a final help check on `0a4ba875`. | Check ordinary and ART modes, visible and hidden menus, eligibility, value text, dispatch and cleanup. The successful action cannot establish that every mode exposes it. No evidence resolves [AFL during setup](physical/TEST-PLAN.md#what-would-close-each-open-question). |
| O13 | other body only | I specs 75 and 46, static. E-P1 type 3 command 3 selects B0/B1 A3. The handler copies its halfword. The status field at +12 scales by five with an all-ones sentinel. The proposed drive unit draws on M. | This resembles [SF-006](SF-006.md) and [SF-007](SF-007.md). I reports no E-P1 Snap test. Its suggestion to omit calibration cannot establish [PEN-F acceptance](SF-009.md#calibration). |
| O14 | other body only | I README and look-files guide report startup SD loading in E-P1 v2.3 with built-in fallback. Spec 26 describes later reload as a proposal. | Separate startup success from safe runtime reload. [Staged calibration](calibration_loading/README.md) cannot inherit a previous card's eligibility. |
| O15 | other body only | P guide section 8 reports file handles and first-half-press loading. Its earlier mount route was inactive. Test 7 booted but restarted on the first half-press without a file. The guide describes a synchronous file task wait. | Test the trigger, absent card/file, task dependencies and timeout separately. PEN-F [FILECLBK](calibration_loading/README.md#running-main-and-task-context) uses task 17. P's timing, task number and earlier crash cause cannot be assigned to PEN-F. |

### Conflicts and stop decisions

| ID | Classification | Discrepancy | Decision |
| --- | --- | --- | --- |
| X01 | conflicts | C `layout.ld` lines 58–63 describe 42 blocks and a span of `0xaca00`. The stated endpoints `0xa142c540` and `0xa14d9000` differ by `0xacac0`, or **43** strides of `0x4040`. The [allocator cases](../../tests/test_penf_sd_dependencies.py) at `0x60023733` expect slot 42 then wrap to 0. The [filesystem model](../../tools/penf_boot_sd_filesystem.py) also uses 43. | Stop at the allocation boundary. The shifted maximum `0x2a2a` is consistent with slot 42. The comment disagrees with the arithmetic. This alone establishes no runtime defect and grants no storage. |
| X02 | conflicts | C install guide sections 1 and 7 imply a complete return to stock whenever needed. The release restores only main. [Recovery](../../docs/boot/pen-f/RECOVERY.md) depends on a working updater and [settings may survive](calibration_loading/README.md#save-reset-workspace-and-stock-restoration). | Reject unconditional recovery. A07 holds only for component coverage when all other components stayed stock. |
| X03 | conflicts | C roadmap starts its required hardware sequence with full-stock and restore writes. [Our phases 0–2](physical/TEST-PLAN.md#approval-for-later-phases) exclude such writes. | Stop before any write. Retain the idea of staged review for a separately approved future phase 5. |

## Physical questions still open

These are the [owner's acceptance questions](physical/TEST-PLAN.md#what-would-close-each-open-question).
Each row needs our own PEN-F observations under the applicable approval.
The evidence changes what to measure. **Zero questions are closed.**

| Question | What the comparison narrows | Still needed on our PEN-F |
| --- | --- | --- |
| Presets and infinity | O01–O06 make live-view drive plausible and show why readback alone can mislead. | Sensor-plane references, both directions, separate infinity, measured limits and repeat sessions after power cycle and remount on the f/1.8. |
| Stop and settle, query behavior | A02–A03 and O03 distinguish a possible display value from the reply. | Independent motion and stop observation, motion-free queries, timing uncertainty and [fresh D1 writes after stop](SF-008.md#query-timing) for the current attempt. |
| Loss, unsupported lens and failure | O07 and O10 separate missing, refusing and inaccurate lenses. | Verified identity, loss between polls, timeout, cancellation and late callbacks. No automatic reactivation. |
| 17 mm clutch | No direct narrowing. The f/2.8 study provides no sliding-ring result. | Verify [polarity, takeover and continuity](clutch_source/README.md) on the first-generation f/1.8. |
| LCD and EVF | N01–N05 give a panel 10 candidate and an INFO visibility dependency. O04 warns of lag. | Test both panels, eye switching, MF assist, INFO, glyphs, clipping, clearing and idle expiry. Confirm transitions with no key input. |
| F01 orphan release | O08–O10 show why successful presses can conceal a missed cleanup. | Observe Fn1 and Fn2 releases, assigned and unassigned, through sleep and restart. Check the next press and deferred work. |
| AEL/AFL and assignments | O09–O12 identify separate list, eligibility and dispatch checks. | Compare actual mappings, lock profiles, remapping while held, stock AE retention and possible AF in each context. |
| AFL during setup | O12 motivates comparing ordinary and ART contexts. It gives no direct AFL result. | Observe menu-open delivery, hold through OK, release, deferred focus work and exposure isolation of both dials. |
| Half and full press | A05, N06–N08 and O15 identify competing work at half-press. M's capture metadata lacks an exposure-time trace. | Correlate stock requests, motion, position and exposure against controls. Check capture latency and focus retention. |
| C1–C4, Myset and storage | N07–N10 and O14–O15 narrow file access only. X01–X02 limit reuse. | Verify bank recall, stock COLOR and retained values separately. For any later SD design verify transfer, trust, card changes and invalidation. |
| Sleep and wake | O10 supplies a simulated reset case only. | Distinguish blanking from sleep. Observe parking, both lens reset choices, key cleanup and session renewal. |
| Movie and playback | M 5.9 describes re-drive after a changed row. No evidence narrows PEN-F mode ownership. | Verify withdrawal, ordinary operation and fresh acquisition on return. |
| Connection, installation and restore | A07–A08 identify component boundaries. No evidence narrows phase 2 connection safety or exit. | Separate approval and observed teardown for phase 2. Require a reviewed fallback and a [firsthand report](../../CONTRIBUTING.md#hardware-testing-for-firmware-patches) for any later build. |

## Procedure and restore assessment

**Do not adopt C's sequence for phases 0–2.** Phase 0 ends after stock
manual photographs and review. Phase 1 covers approved stock controls
without a connection. Phase 2 covers a separately approved connection
and teardown only, without commands. Query and motion work retain their
own phase 3 and 4 gates.

C's roadmap progresses from official stock and a rebuilt stock round trip
to a reversible OSD marker, a small main data change, a pass-through hook
and isolated features checked offline first. The install guide describes a
direct release path. Neither document records a successful restore at each
stage for that release. A changed label or a reported LED pattern cannot
prove a full write, the physical updater entry path or subsequent recovery.

### Package identities

The following SHA-256 values come from C's patch header and development
builder. The public builder checks the full stock input, takes a prefix
of the declared size for restore and applies a sparse delta to a separate
copy. It compares output digests to metadata in the same patch. Its
`verify_dir` can check files on disk. We inspected the metadata only.

| Source | Scope | SHA-256 |
| --- | --- | --- |
| C v0.6.1-dof `DCOLYMP/E1229999.BIN` | Modified `0100`, 21,364,736 bytes | `432de1f776936de65a755b7f458b2f89bed471dd6301f1a6603b8fb8140bf177` |
| C v0.6.1-dof `restore/E1229999.BIN` | Stock `0100`, 21,364,736 bytes, external candidate only | `e5523d1765b31a5b7d5e7fa6f30341d79eacb503234b26f8a26b21278d01ca83` |
| C development base | HSL alpha-20261017 main plus OSD | `4f9a36e6742728ded3d9b443915355f1d1eea0371e1da673f322de970994f717` |
| C development restore | Stock `0100` plus `0101`, 44,433,408 bytes | `e13f9813d01d15441082ed907966aec54356d70ba0f75ae9b6c2b259ff01f26a` |

Read the header without applying the patch. Set `clone` to the pinned C checkout.

```sh
LC_ALL=C strings -n 25 "$clone/releases/v0.6.1-dof/caduceus_penf_v061_dof.xpatch" |
  grep -E '"(version|target|stock_size|stock_sha256|main_only_size|patched_sha256|restore_sha256)"'
```

The development builder produces both install scopes, re-parses them
and checks payloads, headers, trailer metadata and checksums. Its restore
is the two-component pair. The roadmap's earlier `caduceus_v01` results
and v0.6.0 source comments cannot identify the v0.6.1 release binary.
We have no independent source-to-release comparison or physical round trip.

### Before any future phase 5 decision

1. Establish exact stock 3101 component history and settings, including
   stock OSD and COLOR saturation within −5…+5 for Current and C1–C4
   when leaving an extended build. Exclude unknown prior changes. Keep
   HSL intact and separate. The [first Snap scope](../penf_snap_integration/variants/README.md)
   prefers main alone. A full stock write or OSD experiment would extend it.
2. Independently hash and compare the untouched wrapped stock extents.
   Keep install and restore separate with distinct pinned identities.
   Require exact round trips, complete component coverage, metadata,
   checksums and a decoded diff confined to reviewed edits. No Snap install
   or verified Snap restore hash exists here.
3. Review [placement](../../docs/safety/CODE_SPACE.md), load order,
   task and RAM ownership, stack, timing, displaced instructions, failure
   paths and stock regressions before proposing a build. Address X01.
   Retain one change per review and a matched restore for each scope.
4. Require explicit owner approval, known power and media conditions,
   observable completion, stop criteria and a viable fallback for the
   precise starting and failure states. [Main writes](../../docs/boot/pen-f/RECOVERY.md)
   span 163 erase units. Some upper calls lose lower errors. Known HSL
   recoveries cover specific states. Independent rescue and automatic
   rollback remain unproved. Without a viable fallback, stop.
5. For any approved future trial, record exact hashes, installation,
   boot, restart, feature behavior, AF/MF, exposure, displays, COLOR,
   banks, failures and return to stock from a functioning state.
   Verify settings and normal operation after restore separately.
   A successful boot alone cannot qualify Snap.
