# PEN-F 3101 MF sources, loss and read-only observations

**The steady MF indication can come from lens replies.** The same reply bit
can be ignored for a different lens ID or channel. A body input and a
communication error can both force MF on without any new status frame.
A late worker can miss the entire excursion. A late UI snapshot can report
the previous mount's level. **Keep Snap unavailable on uncertain continuity,
source, freshness or ordering.** No test here identifies a physical control
on the M.Zuiko 17 mm f/1.8.

Scope is the stock Olympus PEN-F E122 3.1 build 3101 decoded main block.
All PCs and data addresses below use its CPU mapping. **S** means static
analysis, **N** means stock MN10300 instructions under bounded GNU simulation
with synthetic inputs, and **P** marks a question requiring physical evidence.
The session test is a separate Python model. There is no patch, reserved hook,
device access, optical evidence or change to the stock reports.

## What the worker reads

`0x6184d758` is the address **passed as the slot argument**. The worker
reads the cache directly at that address. All four identified writers
store its **low byte**.

| Store PC | Source and nearest entry | Value and publication | Evidence |
| --- | --- | --- | --- |
| `0x6015c2ae` | Lens task `0x60155dc3 → 0x60155e16 → 0x60155f48 → 0x60155fcc`, command 1 or 4, `0x60155fe6 → 0x6015c224` | Constant `0xff`, independent of ID, presence and reply. No MF enqueue at this store. | S chain, N store |
| `0x6015d008` | Cleanup `0x601566d8 → 0x60156708` or body callback `0x6017c91e → 0x6017c9a9`, both to `0x6015cfdc` | Constant 1 even if already 1. Direct enqueue at `0x6015d01a` bypasses comparison and deferred dispatch. | S and N on both branches |
| `0x6015d2e0` | Setup completion `0x60156c41 → 0x60156ccf` or cleanup tail `0x60156716 → 0x6015673a`, both to `0x6015d1d9` | Recompute from presence, channel, ID and descriptor state. Only a change calls `0x6015e0e5` at `0x6015d2ec` with `0x02021519`. | S and N, including absent and setup cases |
| `0x6015d3a0` | Eight callback sites enter `0x6015d354`, detailed below | Same comparison and event at `0x6015d3ac`. Buffered state can be old. | S all eight, N Live View and D1/AD |

The producer `0x6017c7b0` writes a handler and an address. The consumer
`0x6017c779` enters `0x6015df08`, which loads a **halfword** at
`0x6015df30` (also `0x6015df1a` with diagnostics). Exactly 1 calls
`0x6019ba34` at `0x6015df3d` with argument 0. Exactly 0 calls it at
`0x6015df65` with argument 1. Other values skip both. N preserved a high
guard byte of `0xa5` at initialization and on an update. The resulting
`0xa501` suppressed publication despite a changed low byte. The other cases
supply high byte zero. Its real initialization remains open.

**Coverage of the search (S).** [The inventory](evidence.json) contains
unaligned little-endian literal locations and relative call/jump candidates
over the full decoded block. Of nine exact MF address operands, four belong
to the stores above, two to byte loads (`0x6015d2d5`, `0x6015d395`) and
three to address arguments (`0x6015d014` forced, `0x6015e421` immediate,
`0x6015e511` deferred).
The scan includes possible adjacent overlapping bases. The neighboring
`0x6184d756` references concern another halfword. No direct `0x6184d759`
literal was found. The worker has three pointer references. This bounds
the writer inventory to the decoded references and traced table paths.
Computed aliases, wider bulk initialization, indirect callers and writes
from other processors or DMA remain possible. A literal alone proves no
access. The `inline_presence_clears` array matches the decoded clear and
halfword store sequence starting at `0x60156330`. The `cleanup_calls`
keys are statically traced enclosing entries and the values are call PCs.

## From a lens response to a level

The main descriptor pointer is at `0xa1c40090`. The following metadata
and setup tests start at successful type-5 callback `0x60174d81` with
a supplied non-null reply. They establish the input fields independently
of controller delivery.

| Selector | Stock path and result (S, N) |
| --- | --- |
| `0x01` | `0x60174efc → 0x601627b5` writes the first byte then the little-endian halfword at `0x601627c4` and `0x601627cf` to channel 0 at `0xa1c492d0`. Channel reset at `0x60161067` uses `0x0b0a`. |
| `0x20` | `0x60174e7e → 0x60161325` copies six bytes from reply offset 2 to descriptor `+0x240` at `0x60161354`. The diagnostic at `0x60168285..0x601682ec` identifies this field as ID. Only the first four bytes enter the MF comparisons. |
| `0x21` | `0x60174e1f → 0x60161172` writes the first little-endian halfword with bit 15 set to descriptor `+4`. The setup builder `0x60156bda` installs `0x60156c41` and selects `0x21` or `0x22`. The latter shares this initial parser path (S). |

For channel 0, let `state` be the little-endian word at descriptor `+4` and
`id` the little-endian word at `+0x240`. The two writers call `0x6015e5eb`
and then `0x6015e632`. The following cases describe the resulting level
in program order, without concurrent writes.

1. Presence `0xa1c3fdec` other than 1 returns **1**. Removal can look like
   manual takeover.
2. `0x601636db` tests `channel != 0x0b0a and (channel & 0x000a) != 0`.
   When false, **1** requires state bit 0 and either `id == 0x01080000`
   or low half 1 with high half outside `{1, 2, 4, 5, 0x13}`. Otherwise
   the result is 0.
3. When true, `0x6015e6da` accepts the flag read via `0x6015e628` or either
   ID `0x10010006` or `0x10110002`. Those IDs alone give **1**. The flag
   at `0xa1c3fe02` ends at 1 only for this branch, channel at least
   `0x110a`, `0x6184d741 == 0` and state bit 28 set. `0x6015e610`
   can write 1 **before** the bit test clears it at `0x6015e61f`.
   An isolated intermediate store is ambiguous.

**Setting (S, N).** `0x6015d04d` checks for two zero leading ID bytes,
the second channel branch above, threshold `0x110a` and bit 29 at
descriptor `+0x8574`. On a match, `0x6184d740` becomes 0 and
`0x6184d741` starts from bit 29 at `+0x85bc`. Otherwise they become 1 and
0. Setup calls this at `0x6015d261`. Steady updates can call it at
`0x6015d374` on a rising state bit 15. When the first byte is zero,
`0x6015d195` reads parameter `0xf8c1` via `0x600750ee`. A zero return
sets the second byte to 1, suppressing the bit-28 route. A change calls
`0x6015d0b5`. Four cases supply the service result and stop or skip the
command at its checked boundary. Static diagnostics at
`0x6016cd19..0x6016cdd3` and labels at `0x601bcca1`, `0x601bccb7` and
`0x601bccce` associate the setting with MF clutch disable. Neither its
real value nor lens support is known.

### All eight direct calls to the steady update

For the two N routes, [SF-007](../SF-007.md#interrupts-and-software-queue)
supplies the activation, controller and software interrupt fixtures.
The chain runs from `0x6017cf68` through extractor `0x6017dd81`,
completion `0x6017d34e → 0x60181499 → 0x60180ede` and software queue
`0x60080530 → 0x6008066f → 0x60180f61` to the upper callback. Stages
reuse the captured descriptor and reply across bounded runs. The parent
dispatcher is `0x60170c4b`.

| Callback → call site | Input to descriptor `+4` | Evidence |
| --- | --- | --- |
| `0x60180410 → 0x60180426` | Live View C1/80, `0x60174d81` selector `0x45 → 0x601651c7`. `0x60165216` writes reply bytes 0–3. | N |
| `0x60180591 → 0x601805a5` | D1/AD, `0x60172799` selector `0x1003 → 0x60162810`. `0x6016284c` and `0x6016285d` replace only the low byte with reply byte 3. Bit 28 can survive from an earlier frame. `0x6017291e → 0x6015e5e2` also sends bit 0 to the separate AF STOP field `0xa1c3fe00`. | N |
| `0x60171c35 → 0x60171d0f` and `0x601743da → 0x601744b4` | Branches through `0x601651c7` or `0x60161172`. A callback alone does not establish a new parse. | S |
| `0x60173de3 → 0x60173e99` | Live View parser `0x601651c7`. | S |
| `0x60172799 → 0x60172942` | A1 via `0x60162875`. The merge shifts byte 2 by three, retaining bit 0. A channel-dependent branch at or above `0x120a` can replace the word at `0x60162950`. | S |
| `0x601753a4 → 0x6017540b` | `0x60162968` replaces the low byte with reply byte 3. | S |
| `0x6017fe1b → 0x6017fe34` | Success and a non-null result from `0x60160fb1` suffice to reach the call. No fresh copy established here. | S |

**Copy control (N).** With channel zero and synthetic ID 1, the offered
bit and previous buffer bit are opposites. A full 30-byte Live View or
four-byte D1 copy selects the offered bit. An inhibited copy selects the
old bit. Reported counts and successful callback status match. Cross both
conditions with both previous cache levels and both offered bits. Only
changes enqueue MF on the immediate path. The rest of the 43 update cases
vary ID, channel, bit 28, suppression and the high guard.

The request and Live View parser use the existing zero mode fixture.
Metadata arrives in separate parser runs and is supplied at the update.
The steady matrix seeds `0x6184d740 = 1` and varies `0x6184d741` to
isolate the flag test. These combinations need not all be reachable
from one setup. The separate setting cases run the capability checks.
No run authenticates an ID or establishes the sequence sent by a real lens.

## The SF-011 getter reads a separate snapshot

[Synthetic input fixtures](../../penf_snap_integration/BOUNDARIES.md#mf-switch)
cover both variants. The switch row at `0x609b5530` reaches
`0x6075ddaa → 0x60314faf → 0x603150a0 → 0x60198e64`.
The group lookup at `0x60198edb → 0x6019ad02` uses group 7
(`0x601c3ec0`) and key `0x1519` (`0x601c3ddc`). With the tested filters
empty, diagnostics and option `0xa1c5a770` clear and a modeled null
result at `0x600750db` for key `0x9fd4`, saved bit 12 set returns 0 and selects `0xe7` (MF on).
Clear returns 1 and selects `0xe8` (MF off).

| Writer or producer | Source, value and dependency | Evidence |
| --- | --- | --- |
| `0x6019b9c7`, `0x6019b9d7`, `0x6019ba04`, `0x6019ba22` | `0x60041f0b → 0x60197d9f → 0x60198d68 → 0x60198db8 → 0x6019b99b`. Relocated fill `0x4700159a` clears saved `0xa1c583e8` and pending `0x61850594`. OR defaults into saved, then copy to pending. Both variants finish at zero, independent of lens state. | S callers, N initialization |
| `0x6019bad0` / `0x6019bae7` | MF worker → `0x6019ba34` clears / sets pending byte 1 mask `0x10` for argument 1 / 0. `0x6019baf5 → 0x6019a477 → 0x6019a482` queues both bytes in group 7. Depends on the halfword when consumed. | N |
| `0x601991be` | Generic `0x60199039` copies saved to stack and changes the selected bit there. `0x601991c7 → 0x6019a482` queues the group independently of pending. Supplying MF and argument 0 / 1 gives set / clear, with no lens input. | N injected key, S callers only |
| `0x60199e19` | Input task `0x60197dbe → 0x60197e26 → 0x601998f3` pops via `0x6019a504`, then `0x60199967 → 0x60199dee` copies each changed byte to the saved group. Its sole source here is the queued value. | S task, N from poll |

Other calls to `0x6019ba34` use key `0x2202` (`0x6015dfbb`, `0x6015dfe0`,
`0x6019a116`), `0x02020501` (`0x60322d07`) or `0x3001..0x3009`
(`0x60322d8a`, `0x60322d94`). They target other bits and can carry the
pending MF bit in a full snapshot. Other direct `0x6019a477` producers
select other groups. The generic callers listed under `references.relative`
include variable keys at `0x6019a965` and `0x6031513e`. No real caller
selecting MF on that route was established. The saved address at
`0x6019a623` is used for a diagnostic read. The table base `0x601c3e6c`
and the saved pointer in the group row account for indirect consumption.

Saved state changes before delivery at `0x600424dc`. Delivery can be
gated off. The translator can also report **off with saved bit 12 set**.
N used either a matching key at `0xa1c58b14` with zero value
(`0x602edfbb`) or an event entry at `0xa1c588bc` with wildcard `0xffff`
(`0x602ee182`). Both reach `0x60315022`. Actual filter activation is
unknown. The level cannot establish fresh manual clearance by itself.

## Loss, remount and ordering

### Communication error and setup

**S.** `0x6015ce26` installs `0x6015ce5e` before `0x601805e0`.
The path through `0x6018063b` supplies `0x60180664` to `0x60187ab7`.
The inventory maps 43 enclosing entries to calls of `0x601566d8`,
including direct setup failures and the `0x60157062` wrapper.
`0x6015884c` is itself a helper reached from `0x601585b8`, `0x601586bc`
and `0x601587cc`. The nine calls to `0x60157062` include completion
paths in `0x6017fe1b`, `0x60180299`, `0x60180410` and `0x601806b1`.
Cleanup can queue trouble at `0x601566e4` if presence is still nonzero.
A single error path cannot establish universal ordering.

**N.** Four schedules cross the previous level with the restored level.
They retain the work ring, cache, descriptor address and synthetic ID.
The following order refers to stores and queue insertion, before any
assumption about worker scheduling.

1. Inject nonzero completion at `0x60180664`. `0x601806a6` dispatches
   `0x6015ce5e`, which clears enable `0x6184d730` and calls `0x60159005`
   at `0x6015ce9c`. `0x6015900e` clears presence while MF retains its
   previous value.
2. `0x6015cea1 → 0x60157062 → 0x6015707d → 0x601566d8`.
   `0x601566e9 → 0x601615f3` resets descriptor `+0x23c..+0x28f`
   including ID. `0x60156708 → 0x6015cfdc` forces MF to 1 and queues
   the worker even if already high. The old state word still exists.
3. `0x6015670e → 0x60156716`. `0x60156733 → 0x601612a4` resets
   `+4..+0x23b` using the template initialized via `0x60160f4e`.
   `0x6015673a` recomputes 1 while absent, with no second MF edge.
   `0x6015673f → 0x6015c91c` combines enables `0x6184d730/732`.
   `0x60156745 → 0x6015c968` compares with `0x6184d746` and enqueues
   `0x6015ca83` at `0x6015c982` on a change.
4. Supply a separate successful reacquisition with main enable set,
   the same ID and a parsed `0x21` state of `0x8000` or `0x8001`.
   Insert the separate parser's zero-seeded state region at `+4..+0x22f`
   and the six ID bytes into the reset descriptor.
   At `0x60156c41`, `0x60156c8d` queues the **same** lens handler
   **before** `0x60156c94` stores presence 1. MF remains 1 at the
   indirect call `0x60156ccd`. Omit that call and resume at
   `0x60156ccf`. Recomputing 0 queues a new MF worker. Recomputing
   1 leaves the forced value and produces no additional edge.

In the immediate path the probe supplies a zero dispatcher gate and
clear option at `0x6184d7dc`. The six `levels` in each record cover entry, presence clear, force,
absent recomputation, setup callback and final recomputation. In both
directions `0x6015ca83 → 0x6015ca8d → 0x600424cf` supplies **`0x04060000`
with argument 0**. Rows `0x609b50b4` and `0x609b50bc` share the same
raw event for `0x16` (EV_LENS_DOWN) and `0x17` (EV_SETUP_LENS).
On a fresh stack `0x6075dd64..0x6075ddc7` selects the first row for
both. Later application handling remains unknown.

### Body input

**N boundary, S wiring.** `0x6007d339` supplies IRQ 117 and handler
`0x6007d6d0` to `0x60086c9c`. `0x6019bfd0 → 0x6007d3cf` registers
`0x6019bff6` in the list at `0xa1c38abc` under modeled service returns.
The handler stops on the **first unmapped read**, `0x6007d6db` at
`0x98e00050`. A separate start at the callback loop `0x6007d6ee`
uses that list, reaches `0x6007d703 → 0x6019bff6` and stops on
`0x6007d43c` at `0x98e00058`. Neither fault is resumed. Only static
analysis associates bit 31 at `0x98e00064` (`0x6007d468`) with group
0 bit 3, key `0x121c` at `0x601c368c` / `0x601c36b4`, active low.
Its physical wiring and electrical meaning are unknown.

**N downstream.** The static registration path `0x60155cd9 → 0x6017c863`
reaches `0x6017c895 → 0x6019934c`. Starting at `0x6017c88a` captures
the registered callback. Inject a separate sample and changed mask at
`0x6019c02e → 0x601994b0 → 0x60199634 → 0x6017c8b4`. With
`0x6184e338` clear, `0x60080530` receives `0x6017c909` for low and
`0x6017c9e2` for high. Re-entering those functions selects `0x6017c91e`
and `0x6017c9f7` respectively at `0x6008593a`.

With both channels present and `0x6018082c` modeled as zero, the low
branch queues trouble via `0x6017c979 → 0x6015e59e` **first**.
`0x6015ddc0` supplies `0x04060060`, translated to `0x18`
(EV_TROUBLE_LENS). After omitted shutdown services, `0x6015cafe` resets
the channels, `0x6017c9a2 → 0x60158fee` clears both presence halfwords
at `0x60158ffa`, then `0x6017c9a9` forces and queues MF on.
Further calls to `0x6015e57b` at `0x6017c9be` (clear deferred storage)
and `0x601806b1` at `0x6017c9d2` (possible reentry via `0x601806b8`)
are static only.

### What can survive two polls

- **Late pointer.** For `0 → 1 → 0` the original queued worker reads 0
  after setup. Its group snapshot equals the previous saved level, so no
  MF event is delivered. Identity, pointer, presence and final level can
  all match their pre-loss samples.
- **Late value.** In an alternative schedule the worker runs before setup.
  Delivering that saved snapshot after a low remount sets the UI to the
  old forced 1. A later correction is possible. Its timing is unknown.
  The two schedules use separate consumers. Selecting a slot for inspection
  does not simulate draining all intervening work.
- **Session model.** [Op.LOST](../../penf_snap_integration/protocol.py)
  and `observe_lens(None)` are explicit inputs to the models. No stock
  publication was proved to generate that input. The Python test injects
  loss while ready, checks restoration of C-AF and rejects a prior-session
  clear after the same ID returns. Invalidate at the earliest evidence of
  loss or uncertainty, expire all previous work and require a new session,
  fresh manual clearance and new positioning evidence. Waiting for the
  translated level can miss the interruption.

## Read-only integration candidates

These are places to observe existing execution or publications. No safe live
instrumentation method, ownership of a callback or order across tasks is
assumed. P applies to actual availability and timing throughout.

| Observation | Existing boundary | Evidence and limit |
| --- | --- | --- |
| MF source | Observe the result of `0x6015e632` at `0x6015d2d5` / `0x6015d395` with current channel, ID, state, presence and receipt provenance. Also watch the initialization and forced stores. | N for the modeled writers. Additional readers `0x60435108`, `0x60435127` and `0x604351a1` are S. P for the clutch and its polarity. |
| MF publication | `0x6015e0e5`, queue `0x6184e234` and worker `0x6015df08`, then `0x600424dc` with `0x02021519` and saved group 7. | N. Forced delivery bypasses the dispatcher. [Deferred events](../deferred_switches/README.md) can cancel, overflow or sample later. Observe as warnings only. |
| Loss / attachment | Monitor presence writes at `0xa1c3fdec`, enable changes and the comparison at `0x6015c968`. Cross-check the pointer and ID. Treat `0x600424cf` events `0x04060000` and `0x04060060` as reasons to invalidate and recheck. | N for the two orders above. S for the full inventory including startup `0x60155cac`, 56 inline clears, five call sites to `0x60159005` and seven to `0x60158fee`. P for gap-free coverage and session identity. |
| Reply ownership and actual copy | At `0x6017de8a` inspect register `a3` and live `0x6184e33c`, active `+0` upper descriptor and `+0x28` destination before release. Bind to the current session and activation. | N here and [SF-007](../SF-007.md). Reject incomplete or ambiguous copies even when count and status match. |
| Focus request result | [SF-006](../SF-006.md) follows `0x60172799 → 0x60170c4b → 0x6015c583 → 0x6017bb96`. Selector 3 converts the two-byte A3 reply at `0x6017bc27..0x6017bc46` and stores the result at local `+0x38` and status at `+0x0a`. | Prior N. Require a successful ACK bound to the current attempt. P for optical meaning. |
| Motion and position | After independent motion stop, require a new D1/AD activation, four actual writes and successful callback. Observe `0x60162810` and `0x60180591`, descriptor valid count `+0x24`, first pulse `+0x26` and timestamp `+0x228`. | N and [SF-008](../SF-008.md). Neither stop loop (`0x6046d52c`, `0x6046db56`), ring activity, AF STOP nor a matching pulse alone proves readiness. P for stop, limits, calibration, tolerance and optical focus. |

## Reproduce

From the repository root, the first command runs **10 tests** with no
firmware or GNU binary. The second requires the existing read-only decoded
image and verified GNU engine. It verifies preimages, reruns the cases and
compares [the saved results](evidence.json) byte for byte. The shared runner
includes the ten tests in every mode. Run the native comparison separately.

```sh
python3 -B -S research/penf_snap_focus/clutch_source/test_evidence.py -v
python3 -B -S research/penf_snap_focus/clutch_source/probe.py --compare
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

The stock [container manifest](../firmware-decode-manifest.json) supplies
the first hash. The probe reads the decoded payload and engine. The
container is unnecessary for these runs.

| Input | SHA-256 |
| --- | --- |
| Stock container | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Main block at `0x60021020` | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| [GNU engine](../penf-build-verified.json) | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |

[The probe](probe.py) records **57** half-open code/data windows in
addition to using existing verified inputs. The **68** cases comprise
one MF initialization, two UI initializations, four generic requests,
four filter controls, one board boundary with two independent stops,
four board samples, one body cleanup, 43 updates, four setting cases
and four loss/setup pairs. Each `inputs` field hashes ordered simulator
manifests (registers, mapping hashes, stops and limits) or a composition
of stage digests and transfer evidence. Nested workers and observations
have their own hashes. The test pins the entire JSON.

New switch runs have a 900-instruction bound per step. The reused input
fixture allows 5,000. The probe checks expected stops and treats every
unexpected fault as failure. It supplies synthetic RAM, call frames,
clock and controller inputs from existing fixtures, synchronization,
allocation and wake results. Selected service calls, timer and resource
release, the settings loop for `0xac81`, an indirect setup callback and
the reacquisition interval are omitted. The model selects work slots
and injects UI calls on fresh stacks. No scheduling, complete handshake,
application dispatch or physical timing is inferred.

For independent static review, repeat [SF-005](../SF-005.md#reproduction)
at the listed entry PCs. The full reference inventory runs in the probe
without a standalone disassembler. Example commands with GNU objdump follow.

```sh
objdump=/path/to/mn10300-elf-objdump
python3 -B tools/penf_disasm.py --objdump "$objdump" --refs 0x6184d758 \
  --start 0x6015cfdc --stop 0x6015d3b1
python3 -B tools/penf_disasm.py --objdump "$objdump" --refs 0x6015d354 \
  --start 0x6015e5eb --stop 0x6015e723
python3 -B tools/penf_disasm.py --objdump "$objdump" --refs 0xa1c583e8 \
  --start 0x6019b99b --stop 0x6019bafa
```
