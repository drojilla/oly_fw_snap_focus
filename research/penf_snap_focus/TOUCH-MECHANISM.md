# Keeping the touch shutter off during Snap

Olympus PEN-F E122 stock 3.1 build 3101 only. First-generation M.Zuiko
Digital 17 mm f/1.8. Source baseline `1b76ffa2ef5ac6f9b9de6e45643dde3f93c42c22`.

**I. Recommend B with an independent check for other release paths.**
Leave setting 427 alone. If touch shutter is on, refuse Snap and show
**Turn off touch shutter**. Withdraw immediately if it becomes enabled.
A change to 427 alone cannot certify suppression. In a separate pair of
stock handlers, even **427 = 0** allowed shooting and release statuses
with focus bracketing enabled. Keep Snap unavailable until every touch
release path is excluded, pending work has drained and order is known.

**I. Stop at design review.** A normal edit of 427 changes RAM. If a
stock save runs before restoration, preserving the original setting
across a subsequent power loss requires another persistent write. The
first release cannot rely on that repair. The five implementations and
their oracles remain unchanged. No readiness or parity claim for touch
inputs follows from these trials.

**V** marks static evidence. **V, GNU** marks bounded MN10300 execution
with synthetic inputs. **I** marks inference or proposed behaviour.
**U** marks missing evidence. Addresses are hexadecimal main CPU addresses
unless identified as RAM, file offsets or logical flash. IDs, statuses
and indices are decimal. The [static touch study](TOUCH-STUDY.md) gives
the gesture, shooting and MF release paths. This study adds a
[probe](touch_mechanism/probe.py) and [results](touch_mechanism/evidence.json).
There were no physical tests.

## A. What an override would change

### Readers and writers of 427

**V.** The 0106 backup schema names `MODE_TOUCH_ENABLE` with flag 1.
Values are **0 Off**, **1 On with release**, **2 On without release**.
The conversion list at `0x603df486` is ordered **0, 2, 1**. The six
[setting maps](STORAGE.md#static-survey) have one entry for `0x6de1`,
ID 427 at `0x603fa804`, index zero. There is no 427 entry in the 460
callback descriptors at `0x60372a6c`. Generic access still applies.

| Representation | RAM | Stock access |
| --- | --- | --- |
| Typed current | `0x61b7bc7f`, Mode offset `0x1bf` | One byte. Directory `0x61c2b8d4`, cached pointer slot `0xa1c59260`. Get `0x602f024a`, set `0x602f029d`. |
| LIVE | `0x61b92b78`, Mode offset `0x170b8` | Key `0x8b54`, word 427. Get `0x602f073c`, set `0x602f0762`. |
| ACTIVE | `0x61b93f64` and `0x61b9534c` | Key `0x8b64`, parts 0 and 1. Get `0x602f06e7`, set `0x602f0710`. All 54 filters select part 0. |
| Banks | `0x61b7c474` and `0x61b7d85c` plus bank × `0x27d0` | Key `0x85d4`. Whole-bank load `0x602f063e` and store `0x602f067a` cover both parts, including Current and C1–C4 pairs. |
| Staging | `0x6189758c` and `0x61899074` | Setters `0x602f0832` and `0x602f0985`. Compare and publish at `0x602f0b80` and `0x602f0c58`. |

**V, GNU.** Ten ID loads reached `0x60d43678`, each with all three
values. The helper queried 305 first, then 427 through property +8 at
`0x609a4668 → 0x607359ef → 0x6075f551 → 0x602b9da3 → 0x602bad44`.
The 427 read used current via `0x602f024a → 0x600750ee`. The following
table lists every confirmed direct site in the scan. Reading the value
ran on GNU. The surrounding branch descriptions are static except for
the separately exercised viewer, eligibility and write paths.

| Load PCs | Use |
| --- | --- |
| `0x60d1e73f` | Tests 2 in a dispatch branch that can select status 45. |
| `0x60d21765`, `0x60d2191a`, `0x60d21bb1` | Nonzero gate, main shooting or target choice at `0x60d219e2`, and a 2 branch that can emit 47. |
| `0x60d2b68e`, `0x60d2b7a7` | Tests for 2 around the touch action and frame movement paths. |
| `0x60d2c8ec`, `0x60d2c963`, `0x60d2c9d9`, `0x60d2ca4e` | Tests for 2, 1, 2, 1 respectively. The middle two include possible statuses 57 and 59. Even the 2 arm can report 59. |
| `0x60cbaa5d` | Property +8 directly supplies the viewer lookup. |
| `0x60cbf74d` | Property +36 at `0x6073567b` tests eligibility of choice 1. This gives no current level. |
| `0x60d2140d`, `0x60d2b4db` | Both request the next value through `0x60d437f7` with operation 1. Both store status 69. |

**V, GNU.** In both write fragments, all six idle cases followed
`0x607363b3 → 0x6075fcbc → 0x602b9d91 → 0x602bab99 → 0x602c63c0`.
The cycle was **0 → 2 → 1 → 0**. An explicit operation 0 instead took
`0x6075fbed → 0x602b9dac → 0x602badc5`. The paths converge at
`0x602bb63a → 0x602bad1c`. The scalar setter `0x600751c5` saw LIVE first,
then current. The observer `0x6075fedb` saw 427 after the writes.
Six busy cycle trials returned `0xf0000058` with no writes or observer,
yet **all twelve** stored 69. Explicit disable and restore also each
failed in the busy control. No observer delivery outside the supplied
registration or actual queue delivery is implied.

### Other routes that can change the value

**V, GNU.** Stock consistency can reverse a current-only override. Entering the
consistency pass at `0x602bd488` with 427, operation 1 and token 2000
reads LIVE via `0x602bb81a` and current via `0x602bad44`. With no
matching rule, current 0 and LIVE 1 became **1 and 1**. Across 27
cases, 18 corrections ran via `0x602bd3da → 0x602baea3 → 0x602bb736
→ 0x602f029d`. Only the typed key changed. Each correction reached
`0x6075fedb`. The following outputs index LIVE in numeric order.

| Supplied context | Current after consistency for LIVE 0 / 1 / 2 | Choice 1 eligible at +36 |
| --- | --- | --- |
| Baseline, 24 = 3 and 44 = 0 | 0 / 1 / 2 | Yes |
| 24 = 36 | 0 / 0 / 0 | No |
| 44 = 1 | 0 / 2 / 2 | No |

**V.** Descriptor `0x603a05f8` has eight rules at `0x6037d978`.
24 = 36, 37 or 115 selects the all-zero map at `0x6037d960`. The
other conditions are 15210 = 1, 44 = 1 and 4 = 32768, 32767 or
32769. Their map at `0x6037d96c` preserves 0 and replaces 1 with 2.
Respect rule order on overlap. Reverse lists at `0x603a1bda/1c48/1ca4/1cf8`
include 427 under 24, 44, 15210 and 4 respectively.

**V, GNU.** Another reader uses row 516 at `0x609b91d8` of the 557-row
table `0x609b79a8`. The lookup at `0x60760f10` and byte at `0x609b7908`
select `0x60760fec` through `0x609b675c`. From `0x60760f36`, the call
to `0x602b9ef3` with (427, 2, 2000) returned through the wrapper
with results 0, 1 and 0 in the three contexts above. Treat this as a
separate predicate. Neither eligibility check supplies the active value.

**V. Bulk routes.** These can bypass either GUI writer. See the
[bank and reset evidence](PERSISTENCE-AND-PRESETS.md#c1c4-and-reset)
and [publication order](../../docs/color/pen-f/EDIT_AND_CAPTURE_MAP.md#4-bank-changes-and-publication-timing).

- The Mode default header `0x6010c90c` supplies **0**. The independent
  reset word at `0x603c925c` supplies **1**. Initialization at
  `0x602c5ae9` includes all ordinary IDs. The 478-ID list includes
  `0x603cb15e`. `0x602c5cb0` writes defaults to current, LIVE and both
  ACTIVE parts. `0x602c5cfd` targets staging and ACTIVE, also reachable
  with the 1,315-ID list containing `0x603ca916`.
- Entries `0x603cb64e` and `0x603cbd00` occur in the 856- and 855-ID
  lists. Filtered transfers include ACTIVE to LIVE at `0x602c5e7b` and
  LIVE to ACTIVE at `0x602c5f5d`. The 855-ID reset at `0x602c6125`
  includes both parts. `0x602bde5b` resets both parts and staging.
  During dial recall ACTIVE may already belong to the destination at
  `0x602bd696`. Post-commit notification can come after `0x602bd7f9`.
- The [all-ID diagnostic passes](PERSISTENCE-AND-PRESETS.md#ordinary-ids-with-little-metadata)
  at `0x611069aa/b3/d2/dc` cover current and LIVE. The backup flag,
  generic import and restore paths warrant invalidation on settings
  replacement. **U.** Actual participation in each physical backup,
  reset, bank recall and asynchronous notification remains unverified.

**V. Search limits.** Across decoded 0100, 460 little-endian halfword
matches for 427 include 21 immediate-load candidates in the GNU
16-bit data/address register forms. Fourteen were confirmed above.
The other seven are listed in `inventory.other_load_candidates`. Five
pass a second argument to other routines, `0x605678b3` precedes a
branch and `0x60c5cf32` precedes a halfword store. No setting service
was established for those seven. Of 15 halfword hits for `0x6de1`,
only the default and ID map were identified as key entries. The rest
overlap calls, instruction boundaries or wider addresses.

**V.** The 32-bit literal scan found no direct address for the current
byte, its directory or cache slot, its backing byte, the LIVE word,
either ACTIVE word, either bank-0 word or either staging word in either
RAM alias. Apparent 427 words at `0x60fd81d4` and `0x60fd8f60` are
second fields paired with `0x301` in 13-row maps for 509 (RAW Edit 1
quality).
**U.** Computed callers, pointer aliases, other tasks and parallel
processors prevent a claim that every dynamic access is known.

### Why RAM alone cannot guarantee restoration

**V, GNU.** With the ordinary pointers already cached, the GUI and
current getters agreed for all nine valid current/LIVE pairs, including
the six mismatches. The LIVE getter followed its own word. Supplied
current values 3 and 255 also came through with GUI return code zero.
A synthetic one-key RAM override at the parameter directory gave **0**
to `0x600750ee` with a null pointer. The GUI, cached current and LIVE
still read **1**. The GUI call passed `0x61b7bc7f` directly. No card,
parameter import or cache modification was involved. **I.** A shadow
entry can change an uncached read while leaving the shutter enabled.
Changing the cached byte alone risks both consistency correction and
persistence. Redirecting every reader to private RAM has no verified
ownership, lifetime or synchronization contract on this build.

**V.** The [shutdown and backing copy trace](PERSISTENCE-AND-PRESETS.md#save-trigger-comparison-and-backing-copies)
places the Mode request at `0x606efbcc → 0x602f0d1d → 0x6007561f`.
For operation 1, the +8 selection after the preceding successful store
can reach `0x600733d8` at `0x60075703`. The comparison covers Mode
offsets `[8, 0x1fffc)`. Both 427 addresses and the banked copies lie
inside it. The working image starts at `0x61b7bac0`. The observed
descriptor has backing RAM `0xa1ef2c00` and a null second pointer.
The separate downstream selection has two logical flash destinations,
`0x400e0000` and `0x40100000`. Both use the same RAM buffer. There are
15 relative call candidates for `0x602f0d1d`. **U.** No guarantee limits
saves to a single final shutdown point.

**V, GNU.** Four [Mode trials](storage/probe.py) isolated the effect of
the two cells. The explicit edit supplies only the resulting pair to a
separate synthetic Mode fixture. Equal contents returned without a
backend request. In each changed case preparation stopped **at entry**
to `0x600720e1` with the entire `0x20000` bytes selected and backing
RAM unchanged. Each reload used the separately supplied prepared image.
Each one-byte corruption failed validation.

| Counter before | Current / LIVE before | Change | Counter and pair after RAM reload |
| ---: | --- | --- | --- |
| 7 | 1 / 1 | Current alone to Off | 8, 0 / 1 |
| 7 | 1 / 1 | LIVE alone to Off | 8, 1 / 0 |
| 7 | 1 / 1 | Both to Off | 8, 0 / 0 |
| 8 | 0 / 0 | Restore both after that save | 9, 1 / 1 |

**I. Power loss.** With an unchanged context and successful restoration
before any save, the pair returns to its original contents. A loss
before any persistent change should leave the last stored copy intact.
A completed save while overridden could make Off the newest valid
setting. Loss before the repair is durable destroys the volatile record
of the user's choice. A RAM restore alone cannot fix that copy. The two
destinations provide no verified rollback for a valid but unintended
setting. **U.** Interrupted programming, actual next-start selection and
save timing were never exercised. This is a counterexample to the
required guarantee, without assuming that each tap immediately writes
flash.

### Icon and exits

**V, GNU.** With panel setting 426 = 1 and the supplied viewer guards,
`0x60cba8a2` read 426, 267, 4, 24 and 427. At `0x60cbaa6e` the mapper
`0x60c89710` stored a byte at viewer +`0x73`. In order **Off / with
release / without release**, field +`0x2c` of the supplied touch object
equal to 3 selected `0x60f7295c` and **2 / 4 / 6**. Value 25 selected
`0x60f72944` and **3 / 5 / 7**. **I.** A refresh through this route can
reflect the override as a real change to the user's touch icon. B leaves
it under stock control. **U.** Glyph, visibility, refresh latency and
LCD/EVF routing. A displayed Off icon cannot prove exclusion or drain.

**I. Required exit coverage for A.** The busy restore failed even with
a stable context. None of these boundaries has guaranteed restoration.

| Exit | Required ordering and risk |
| --- | --- |
| Fn1 off, withdrawal or manual takeover | Revoke Ready, retire the attempt and resolve pending work. Restore only a still-owned value in the same context. Stock can reject the write. |
| Sleep | Restore before suspension or save. An interrupted task may never resume in that context. |
| Power-off or abrupt loss | Restore before any save. An abrupt loss supplies no final callback. An earlier save may already contain the override. |
| Lens change or removal | Invalidate at first loss. A late restore must never apply a value from the previous mount. |
| Mode dial, C1–C4 recall or video entry | Disarm before staging. A delayed restore could overwrite the destination or revive a release choice masked by a rule. |
| Menu entry, reset or settings replacement | Yield before edits and respect later owner changes, including a change back to the same numeric value. |
| Fault, missing order or unknown ownership | Drop all Snap claims. No reliable opportunity to restore or verify success remains. |

## B. Read-only admission and withdrawal

**V, GNU.** The [Fn1 route](menu_trace/FN-ENTRY.md#assignment-and-action-tables)
already uses the property service in stills. `0x60ba4ea3` is the
`0x5100` down handler. The assignment passes `0x60b9647a` in the
earlier fixture. A child can intercept the press. The 427 getter trials
here were separate calls. **U.** No Snap binding, executable insertion
site or atomic snapshot has been qualified.

**I. Admission.** On an ordered, assigned Fn1 down in settled stills,
after resolving ownership and ordinary notice dismissal, check touch
**before** changing focus, starting an attempt or issuing a lens request.
The proposed host boundaries are [Body.start](../penf_snap_integration/body.py)
before `trace.begin` and [SnapFocusSession](snap_focus_session.py) before
selection. Apply the same guard to every restart, retry and active
distance change. A synchronous read belongs to the triggering input.

1. Read 427 via the current property getter +8, checking both success
   and the returned value. Cross-check raw current and LIVE under the
   same settled mode and mount. Reject missing, stale, invalid, mixed
   or changing evidence. Never infer Off from an error, a grey icon,
   panel setting 426, MF or a disabled EVF pad.
2. With 1, keep Snap off and show **Turn off touch shutter**. On a
   later change to 1, withdraw immediately and show the same reason.
   With 0, continue only after verifying all other touch release routes are
   excluded. With 2, also require proof that target, AF and frame work
   cannot move focus or launch a shot. Otherwise show **Unavailable**.
   Require no pending gesture, AF, release or EVF-pad work in every
   case. Leave the physical shutter and stock cleanup available.
3. Observe change at the earliest available write or context boundary.
   The observed post-write callback `0x6075fedb` is a useful recheck
   point. Status 69 (`TOUCH_CHG_TOUCH_OPERATION`, `0x0200001c`) also
   warrants a fresh read. The still row `0x60db3a64` has a null handler.
   The row at `0x60db45b4` routes to `0x60bafae2` elsewhere. Never
   depend on that handler alone. Observe translation at `0x60bb8cd1` before
   state-specific dispatch, alongside the setting readback. Watch both
   halves of a change, consistency, recall, reset and replacement.
   Withdraw on transition or lost coverage. Recheck before Ready
   and exposure and after a panel, mode, assignment or power change.
   A round trip 0 → 1 → 0 can defeat
   polling. Without continuous coverage refuse admission.
4. Only the owner changes the setting through stock controls. Snap
   performs **zero setting writes, save requests or restores** for B.
   Preserve the destination's values on every exit above. Follow
   [Fn1 dismissal](../../docs/focus/pen-f/SNAP_UI_DESIGN.md#6-edge-cases)
   for an ordinary refusal. Never activate on dismissal, release,
   correction of the setting or wake. A fault requires separate recovery.

### Why checking 427 alone is insufficient

**V, GNU.** With current and LIVE 427 both Off, two independently
entered handlers read only 305 and 864 (`MODE_BRACKET_MF_ONOFF`) through
the property getter. Both used the supplied object pointer at RAM `0x6161cd80`.
Each cell below is a fresh call. A dash means the supplied output was
untouched.

| 864 | Halfword at object +`0x22` | `0x60d2e7c7` | `0x60d2e81c` |
| ---: | ---: | ---: | ---: |
| 0 | 0 or 12 | — | — |
| 1 | 0 | — | 59 |
| 1 | 12 | 57 | 59 |

**V.** References to these handlers occur at `0x60d2465b` and `0x60d2467c`.
Additional candidate stores of 57 occur at `0x60d2c604` and `0x60d2c6bc`. The
icon paths at `0x60d21e5b` and `0x60d2c7d9` can store 58 after other
checks. **U.** Dispatch, hit testing, panel state, accepted requests,
movement and exposure on the camera. **I.** Exclude bracketing and
any unqualified handler or concurrent publication path. No outcome
above proves a physical shot. Detecting a message after dispatch
can invalidate a Snap shot, but cannot undo the exposure.

## Input contract for either mechanism

**I.** Add atomic touch-setting notices and touch shooting observations
to the [shared input clock](../penf_snap_integration/CONTROLLER.md#shared-input-clock).
These are stock-owned observations. The same rule covers acquisition,
motion, verification, Ready, exposure and teardown.

| GUI status | Application message | Response with Snap active |
| ---: | --- | --- |
| 57 | `0x0200000e TOUCH_START_SHOOTING` | Withdraw at the first indication. |
| 58 | `0x0200000f TOUCH_START_SHOOTING_ICON` | Withdraw even if the request has a delay. |
| 59 | `0x02000010 TOUCH_RELEASE` | Withdraw even without a start or with 427 Off. Preserve stock cleanup. |
| 69 | `0x0200001c TOUCH_CHG_TOUCH_OPERATION` | Invalidate the previous sample and recheck. An unsafe or uncertain level withdraws. |

**I.** Also withdraw on escaped shooting gesture `0x4044` (start 0 or
end 1), `0x45de`, or an earlier unresolved release such as CBS 227 /
`0x03000067`. Do not equate every raw contact with a shot. Treat
possible touch AF (including 67, 71, 70 or `0x403e`), uncertain
parallel `0x2e32` traffic and lost ordering as conflicts. The
[message identities](TOUCH-STUDY.md#from-contact-to-an-application-event)
belong to distinct layers. Never synthesize a physical half-press,
full press, matching up or replacement sequence from a gesture.

- **C1 and C2.** A separately delivered notice needs a strictly increasing
  shared integer input sequence in `1..0xffffffff`. Reject booleans.
  The notice has no key phase or press record. An optional generation
  must equal that sequence.
  A contact count, timer, controller ID or replay cannot supply order.
- **C3.** A correctly ordered release observation advances the clock
  and still withdraws. Preserve existing button owners through their
  matching ups. Let stock finish the gesture. A late release still revokes
  readiness even if another layer reported the same gesture.
- **C4.** A missing, malformed, repeated or stale ID, incompatible
  generation or invented button phase invokes the full anomaly path.
  Keep the last accepted clock. Discard drafts, clearance, notices and
  live claims, route to stock and latch Unavailable even from idle.
  Preserve the hazard independently of whether the order was accepted.
- **C5.** Keep bounded validity and conflict state only. No touch key,
  press history, per-gesture clock or deferred replay. A drained sleep
  boundary is required for input clock reset.

**I. Recovery.** For an escaped release retire the attempt and late
callbacks, drop Ready and the painted zone, invalidate the shot as
Snap evidence, latch a body-wide focus conflict and apply
[R3](../penf_snap_integration/CONTROLLER.md#per-key-state-machine) to
uncertain exposure and cleanup. A touch end cannot clear an AFL or
physical-key warning. Require verified drain, independent `FOCUS_CLEAR`,
fresh manual clearance on the current mount in settled photo mode, an
explicit restart and fresh position evidence. **U.** Producer sequencing,
pre-dispatch exclusion, queue drain and physical reconciliation all
remain open. Follow the [separate physical gates](physical/TEST-PLAN.md).

## Reproduce offline

Use the [local decoded inputs](../../REPRODUCING.md), Python 3.12 with
Pillow for the schema helper and the [pinned GNU build](penf-build-verified.json).
The [container manifest](firmware-decode-manifest.json) identifies the
source. Only decoded 0100 and 0106 are read. Stop on any mismatch.

| Input | SHA-256 |
| --- | --- |
| 0100 at CPU `0x60021020` | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| 0106 | `be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d` |
| GNU MN10300 runner | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Touch report | `c21f6c368c9ed92a6d0af4d29d760a8800ea418d413b84a1fd89bad7af31a758` |

```sh
python3 -B -S research/penf_snap_focus/test_touch_mechanism.py -v
python3 -B research/penf_snap_focus/touch_mechanism/probe.py --compare
python3 -B tools/penf_disasm.py --refs 0x602f0d1d
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
```

Recheck the literal address search in both RAM aliases and the two
unrelated 509 maps against the same pinned 0100 image.

```sh
python3 -B - <<'PY'
from struct import pack
import sys
sys.path.insert(0, "research/penf_snap_focus")
from storage.probe import firmware, table

main = firmware()
for cell in (0x61b7bc7f, 0x61c2b8d4, 0x61c59260, 0x61ef2dbf, 0x61b92b78,
             0x61b93f64, 0x61b9534c, 0x61b7c474, 0x61b7d85c, 0x6189758c, 0x61899074):
    assert all(pack("<I", cell + alias) not in main for alias in (0, 0x40000000))
for desc, fmt in ((0x60fd8328, "4I"), (0x60fd913c, "5I")):
    key, *_, rows, count = table(desc, 1, fmt)[0]
    assert (key, count) == (509, 13)
    assert table(rows, count, "II")[8] == (0x301, 427)
    print(hex(desc), key, hex(rows + 8*8 + 4))
PY
```

**V, GNU.** The [menu fixture](menu_trace/probe.py) builds three
registries once with a 100,000-instruction cap each. The 130 measured
calls use at most 15,000 instructions each. They include 30 direct
reads, 12 cycle requests, six viewer calls, six eligibility or table
checks, 27 consistency passes, 37 snapshot reads, four explicit edits
and eight alternate-handler calls. The [Mode fixture](storage/probe.py)
adds 16 calls across four cases. Each comparison or preparation has
a 2,500,000-instruction cap. Reload and validation have 1,000,000 each.
Run serially. Unknown accesses, unexpected stops, missing landmarks
and exceeded caps fail the probe.

Synthetic inputs include CPU 0, stacks, cached pointers, initialized
property and touch objects, reset fields 23, 24, 44, 305 and 478
unless varied, 4 and 15210 zero, and separate synthetic Mode images.
The viewer sets +`0x7d4` to 1 and +`0x7a4` to 3, with 64 and 267 zero.
The stock menu fixture supplies its named idle, diagnostic, service,
synchronization and notification responses. The busy control returns
2 at `0x606b6ba1`. No RTOS scheduling, concurrency, optical state,
physical display, storage programming or camera access was modeled.
Only hashes, addresses, counts and synthetic outcomes are retained.
