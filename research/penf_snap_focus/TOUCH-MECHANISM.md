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
first release cannot rely on that repair. These stock trials establish
no readiness or parity claim for touch inputs. The later [integration
comparison](../penf_snap_integration/PLAN.md#round-thirty-six-digest-changes)
covers synthetic observations and refuses both nonzero modes.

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

## Focus bracketing with 427 Off

**I. Require focus bracketing Off as well.** Keep B. Check 864 directly
even with 605 Off. Also require an idle bracket sequence, no outstanding
lens work and continuous coverage. A late continuation can prepare a
different lens target independently of the touch path. This is sufficient
reason to refuse or withdraw Snap in MF. **U.** No physical exposure,
AF start or optical movement has been demonstrated. Admission remains
unqualified. This supplement uses baseline `f3feff49b33c4328617712188da43bd18289d8b0`.

### How the two handlers get called

**V.** The [contact study](TOUCH-STUDY.md#from-contact-to-an-application-event)
traces the panel callback to `0x60bb8b91`, request 107 via `0x60bb89c1`,
and the response translation at `0x60bb8cd1`. The following windows
start separately at the GUI. A GUI message, a returned status, an
application event and a shooting request each have their own format.

1. **V, GNU.** `0x60d24572` builds three RAM pairs starting at
   `0x6161ccf0`. Each first word is the direct-call sentinel −1.
   The targets are `0x60d1e6ed` (unhandled), `0x60d2e7c7` (start)
   and `0x60d2e81c` (end). The last two pointer sites are
   `0x60d2465b` and `0x60d2467c`.
2. **V.** Panel 0 is requested at `0x60cce30b` and `0x60cce31a`.
   The switch at `0x60d1392d` records the destination in `0x6161be2c`.
   `0x60d13af9 → 0x60d178b9 → 0x60d178d3` selects a list by the
   common service result at +20. The 39-row list contains panel 0
   at `0x60fb211c`, context `0x6000`, layer 31, constructor
   `0x60d22448`. Result 5 selects four other rows.
   **V, GNU.** Start at `0x60d13a6f` with destination 0 and service
   result 0. The view gets table `0x60fbce8c`. `0x60d24a11` selects
   `0x60fc3894` (31, 255). `0x60d2486c` uses `0x60fcab88` to reach
   `0x60d2e7a9 → 0x60d2e78c`, setting `0x6161c608` to `0x6161ccf0`.
   With 426 On, `0x60d2f9db` copies seven enabled gesture flags
   and a zero from `0x60fc3864`. Stop before the panel service.
3. **V, GNU.** Reuse the resulting view, layer, action and touch state.
   Enter `0x60d121db` with GUI message `0x9100`. Key `0xfc` at
   `0x60fb0520` selects `0x60d12349 → 0x60d1242a`. Supply a payload
   pointer at +12, gesture byte at payload +0 and signed x,y halfwords
   at +2,+4. Require 426 = 1 and a matching context (modeled return
   of `0x60d153b0`). The call at `0x60d12553` uses the gesture method,
   then view slot +28 reaches `0x60d22899`. With no window veto,
   `0x60d24a24` uses `0x60bcb4e5` to hit region 244 in the descriptor
   chain `0x60fc3884 → 0x60fc380c → 0x60fc37ec`. Both (0,0) and
   (719,479) pass. Negative x, x = 720 and y = 480 miss.
   Active index +32 must be 255 or 244 in these trials.
4. **V.** The action vectors at `0x60fc3848` give slots 1, 1, 0,
   2, 2, 0, 0 for gesture indices 1 through 7. Flick actually uses
   the release method. Slide has an earlier guard at `0x60d22839`
   and was excluded from execution. **V, GNU.** `0x60d229a4` calls
   `0x60d1e69b` with the resulting slot. The direct branch at
   `0x60d1e6e8` calls the paired function. **V.** The other direct
   call candidate at `0x60d2f86e` is in `0x60d2f728` for a different
   view (`0x60fd0bfc`, constructor `0x60d2f061`). Its identified
   panel rows use layers 22–30. **U.** Indirect callers, shared
   state races and other panel configurations remain open.

**V, GNU.** Both current and LIVE 427 are zero. The GUI property
reads are 305, 426 and, for slots 1 and 2, 305, 864 through
`0x60d43678`. The table gives the status at `0x60d12672` for a centre
hit. Each gesture starts independently. Prior is the halfword at +34
(`+0x22`) of the object pointed to by `0x6161cd80`. A blank outcome
in the earlier direct-call study appears here as the default 44.

| Current 864 | Prior | Touch 1 / long 2 | Release 3 / flick 7 | Tap 4 / double 5 |
| ---: | ---: | --- | --- | --- |
| 0 | 0 | 44 | 44 | 44 |
| 0 | 12 | 44 | 59 cleanup | 59 cleanup |
| 1 | 0 | 44 | 44 | 59 direct |
| 1 | 12 | 57 direct | 59 cleanup | 59 direct |

**V, GNU.** The direct handlers require 864 = 1. Only start tests
prior = 12. Both consume it and set (active, prior) to (244, 0).
Swapping the LIVE value of 864 alone leaves the direct results
unchanged. Unhandled endings can instead reach `0x60d1f5e8`, switch
entry `0x60fb5390 → 0x60d1f93a`. With prior 12 this cleanup sets
59 and (255, 0) even with 864 Off. A missed hit, active 14 or context
mismatch also allows this cleanup on tap. With 426 Off, a null payload
or gesture 0 the tested cases stay at 44. No panel input is generated
by changing the settings in these runs.

**V.** Initialization at `0x60d2f96b` clears prior. The six identified
immediate-12 calls to `0x60d2fcae` include ordinary touch shooting
(`0x60d21a01`), target AF (`0x60d21aad`), the two icon branches
(`0x60d21e54`, `0x60d2c7d4`), a classified hit (`0x60d2c61b`)
and the zoom path (`0x60d2c9bf`). These have their own guards.
**V, GNU.** The switch resets active 14 to 255 and preserves a supplied
12 on entering panel 0. **V.** Destination 203 has a special clear at
`0x60d13ab6`. **I.** A prior gesture surviving a context change is a
credible hazard. **U.** A cold route to prior 12 with 427 continuously
Off, a real switch during that interval and delivery of a new contact
before cleanup are unproven. A fresh tap can already yield 59 without
any such history.

### What reaches shooting

**V.** The 54 pairs at `0x601f942c` map 57 to `0x0200000e` and
59 to `0x02000010`. Resolve these against the state descriptors at
`0x60db52c4`. Event `0x0b00000a` in `0x5101`, `0x5104` and `0x5106`
selects `0x60bb0078`, identified by the focus bracket subapplication
name at `0x60daf1e8`. **V, GNU.** With its logging call modeled, this
handler writes `0x510c` at +96. The [saved state inventory](touch_bracket/evidence.json)
covers `0x5100` through `0x510c`. The following trials deliver the
measured statuses to two selected receivers separately.

| Receiver | 57 start | 59 end |
| --- | --- | --- |
| Ordinary stills `0x5100` | `0x60baf84d` can build `0x4044` with (gesture, delay) = (0, 0) | `0x60baf908` can build `0x4044` with (1, 0) |
| Focus bracket `0x510c` | `0x60db52b4 → 0x60bb0075` returns immediately, even when already started | `0x60db5064 → 0x60baf908` can still build (1, 0) |

**V, GNU.** Use raw MF 25 = 1, 427 = 0, 426 = 1, 605 = 864 = 1,
866 = 1195 = 5, 863 = 1, 4, 44 and 478 clear, P and normal drive.
Vary one field at a time, with 1195 defaulting to zero when either
bracket switch is off. Touch with prior 12 and tap with prior 0
still give 57 and 59 in every variation below.

- Exposure 24 = 3, 4, 5, 6 (P, A, S, M) and drive 0 = 0, 1, 3
  (normal, self, continuous) allow both ordinary messages under
  the supplied grants. The two handlers read neither mode nor drive.
  The ordinary gesture guard reads exposure. No separate drive check
  was observed in the executed fragments.
- Setting 44 = 1 or exposure 115 blocks both ordinary messages
  at `0x606da117`. **V.** `0x606dd447` also has shooting type,
  interval and special exposure guards. Other rejected values of 24
  include 14, 58 and 67, plus manual mode with setting 4 equal to
  32767, 32768 or 32769.
- **V, GNU.** Even synthetic 605 Off, unsupported lens 863 = 0 or
  count 1195 = 0 allows the first ordinary messages with 864 On.
  With slot 6 at `0x61600aac` already set, `0x606da040` permits a
  repeated start with both 605 and 864 On. Either Off stops at
  `0x606da0a4`. This last control injects 57 separately.
  **U.** Menu-selectable combinations, simultaneous panel and
  application states and their scheduling are unknown.

**V, GNU.** Supply eligibility, end-release and recview grants.
The MF path through `0x60ba8c0c` skips frame setup at `0x60ba9209`.
`0x60ba8c87` or `0x60ba8cd1` then reaches `0x607382e8 → 0x606da040`.
Stop before `0x606f11e8`. The following boundaries are separate
experiments along the [still sequence](TOUCH-STUDY.md#touch-shutter-take-preparation-and-the-af-release-check).

1. Deliver the two observed fields at `0x607ebfc0` with the shooting
   table `0x609f7350`. Gesture 0 through `0x60818a7d` with start
   eligibility granted, idle flags and substate 16 sets RAM
   `0x61604838` to `0x50008000`. Dispatch at `0x608422fb` reaches
   the **entry** of `0x608350df`. Denial stops at `0x60818b81`.
   Gesture 1 with clear flags returns without that start. With the
   observed flags and assumed substate 19 it reaches the key-off
   path via `0x608423d1`, stopping at `0x60839bce`. Other release
   substates and `0x45de` remain relevant.
2. Carry only the observed flags into separate preparation and TRIG2
   entries. With the lock and other modeled checks granted,
   `0x60815498` reaches `0x6030e332` with (4095, 5).
   `0x60840ff8` tests mask 375. The actual MF branch at
   `0x60498460` with cached +6 = 1 and 762 = 0 passes without
   an AF result. With 140 clear and raw 25 = 1 the separate priority
   check also passes. Buffer denial stops at `0x60829e96`.
   Success reaches `0x6030e332` with **(3327, 1)**. The control is
   decimal 3327, hex `0x0cff`. This corrects the `0x3327` notation
   in the earlier static study.

**I.** Treat 57 as exposure-capable in ordinary stills. The tested
59 branches end a gesture and could affect work already in progress.
Neither one proves a new AF start or spontaneous release. **U.** The
probe supplies GUI payloads and re-enters consumers. It does not show
that a finger is physically necessary, that the GUI can fabricate
contact, that 57 can escape the bracket receiver on the body, or
that exposure completes. Queued work, alternate consumers, AF outside
these MF branches and parallel `0x2e32` delivery remain unresolved.

### The bracket setting and the lens

**V.** The 0106 parameter schema names 605, 864, 866 and 869.
The diagnostic references at `0x6110775e` and `0x611077ca` identify
863 and 1195. The key table is `0x603fa158 + 4 × ID`. The probe
derives current addresses from the packed Mode objects.

| ID | Stock name | Key | Current RAM | Meaning or reset |
| ---: | --- | --- | --- | --- |
| 605 | MODE_BRACKET_MENU | `0x93f1` | `0x61b9614d` | General switch 0 Off, 1 On |
| 863 | MODE_BRACKET_MF_ENABLED_LENS | `0x8d81` | `0x61b960b1` | Lens eligibility, reset 0 |
| 864 | MODE_BRACKET_MF_ONOFF | `0x8d91` | `0x61b960b2` | Focus switch 0 Off, 1 On |
| 866 | MODE_BRACKET_MF_LIMIT_NUMBER | `0x8db2` | `0x61b960b4` | Limit, reset 99 |
| 869 | MODE_BRACKET_MF_STEP | `0x9731` | `0x61b961a9` | Steps 1–10, reset 5 |
| 1195 | MODE_BRACKET_MF | `0x96e2` | `0x61b961a2` | Internal halfword count, reset 0 |

**V.** 864 is a byte, default 0 at `0x60127200`, choices 0 and 1
at `0x603e3cd0 → 0x603dfac0`, LIVE word at `0x61b9324c`.
The 863 = 0 rule (`0x603a16c4 → 0x603992a8`) maps both choices
to Off at `0x6037d908`. 864 callbacks at `0x603788a4` include
`0x602c014e` and `0x602c2c5e`. Stock linkage includes `0x602bc9b7`
and the count synchronization at `0x602bca69`.

**V, GNU.** Rule lookup `0x602b9ef3` with selector 2 and context
2000 returns 256 for 863 = 0 and 0 for 863 = 1. In a separate
current-mode synchronization call both switches On with 866 = 5
and 1195 = 0 prepares (1195, 5). Stop at `0x602bcab8` **before**
the setter. Either Off or equal counts avoids that call.
The sequence fragment `0x60818677–0x60818697` adds `0x8000` only
with both switches On. **V.** `0x60832be7` tests that mask via
`0x60817ded` on `0x61604860` beside the focus bracket diagnostic.
This is separate from the touch flags at `0x61604838`.

**V.** The frame path calls `0x604352f4` at `0x60478aef`. It tests
1195 and, at initial index zero, can read 869 at `0x60435378`
to calculate a pulse step at `0x6189f614`. The diagnostic at
`0x605e56ac` identifies the focus compensation pulse. The task
dispatch at `0x60486947` increments the selector before lookup.
Key `0x604` at `0x605f017c` thus maps selector `0x603` to
`0x60486b49`, the bracket continuation (`0x605ef78f`).

**V, GNU.** With no touch payload or gesture service, supply a later
frame, step 30 in synthetic lens coordinates and an initially empty
request slot. Each step below retains the modeled RAM. The harness
supplies the next entry independently.

1. With index 1 at `0x6189f5fa`, 1195 = 5 gives result 2, copies
   the step and advances to index 2. Zero gives result 0 and retains
   index 1. The caller at `0x60478af7` checks for result 1 before
   copying into another structure. The observed 2 alone proves no
   continuation dispatch.
2. At `0x60486b49 → 0x604958af` supply +8 = 0, +6 = 1 and +11 = 5
   or 21. `0x60435014` with a present lens, inhibit clear and table
   mode zero subtracts the signed step from lens +38 and clamps
   to lens +20. `0x6015eac8` sets bit 0 at `0x6184d7e1` and queues
   the result at `0x6184d7e4`, offset +2. Phase 4 or an inhibit
   at `0x6189f616` prevents this request.
3. At `0x60170cb1` supply type 2 and event 50 or 52. With allocation
   and activity granted, `0x6015eb77 → 0x60173387` prepares an
   `0xa0/0xa0` request. Stop at the [lens transport](SF-006.md)
   boundary `0x60175f48`. Event 49 misses this
   path. Supply success to the installed callback `0x6017343c` on
   the ordinary branch (`0x6015f013` modeled zero). Stop again
   before submission. The `0xa0/0xb9` request carries the computed
   halfword at +20. From 1000 the target is **970**, from 118 it
   clips to **100**, and step zero leaves **1000**.
4. Force a continuation with the old step still present but 864
   and 1195 already zero. The initial counter check returns 0.
   The independently injected continuation still prepares **970**.
   **I.** An Off readback alone cannot certify that queued work has
   drained. **U.** Whether such a stale delivery occurs is unknown.

**I.** Stock focus bracketing has a mechanism to move focus between
frames without another touch or a new AF decision. This conflicts with
Snap's fixed position even if all touch starts are ignored. **U.**
Producer timing, first-frame step calculation on this lens, capability,
alternate worker branches, bus acceptance, motion, direction, settling
and any final return to the original position need physical evidence.
The synthetic numbers are neither subject distances nor calibrated
motor travel.

### Proposed C1–C5 wording for the next round

**I.** Add the following to the [shared input clock](../penf_snap_integration/CONTROLLER.md#shared-input-clock).
These are proposed requirements for all five implementations and their
oracles. No binding or parity is claimed here.

1. **C1. Order every observation.** A separately delivered touch or
   bracket setting, transition, pending-work indication, drain indication
   or shooting status is an input. Require a strict integer sequence in
   `1..0xffffffff` greater than the last accepted input on the shared
   clock. Reject booleans. A synchronous read belongs to its triggering
   input. Never derive order from a gesture, timer, controller sequence
   or callback. Advance only on a complete valid input.
2. **C2. Keep observations atomic.** These notices belong to stock.
   They have no button phase, key owner or press record. An optional
   generation must equal the sequence. Never turn 57, 58, 59, a bracket
   frame or completion into a shutter edge, a key release or a clear.
3. **C3. Check before acting and withdraw on conflict.** At assigned
   Fn1 down, restart, retry and distance change, before focus selection
   or motion, and again before Ready and exposure, require a coherent
   current-mount stills snapshot and uninterrupted coverage. Check
   successful property reads against current and LIVE. Require 427
   in {0, 1, 2} and 605 and 864 in {0, 1}. With 427 = 1 or 2
   refuse and show **Turn off touch shutter**. With 864 = 1 refuse
   even if 605 = 0 and show **Turn off focus bracketing**. Give the
   touch notice priority when both are On. The [round thirty-six policy](../penf_snap_integration/CONTROLLER.md#touch-shutter-and-focus-bracketing)
   refuses 427 = 2 because this supplement tests 427 Off and cannot
   exclude release in the other mode. Retain independent AF and frame
   exclusion even with 427 Off. Require 864 = 0,
   known 605, 1195 = 0, a drained bracket sequence and no pending
   touch, AF, lens or release work. Other bracket types still require
   independent clearance. Unknown, mixed, stale or unsupported evidence
   means **Unavailable**. Keep Snap off on refusal.
   While active, immediately withdraw on **any 427 or 864 change**,
   bracket configuration or context transition, pending bracket work,
   57, 58 or 59, escaped shooting or possible focus work, or lost
   coverage. Apply this through teardown even on a change back to Off,
   an ignored start or an isolated end. On status 69 invalidate the
   sample and recheck. Show the same reason on a confirmed change to
   On. Uncertainty or a fault takes priority over an ordinary notice.
   Invalidate Ready and the painted
   zone, retire the attempt and late callbacks, preserve valid key owners
   through their ups and allow stock cleanup. Apply R3 to any possible
   exposure. Invalidate the affected shot as Snap evidence and latch
   any unresolved focus conflict. Never write, save or restore a setting.
4. **C4. Reject anomalies.** Missing, malformed, repeated, stale or
   out-of-range order, a mismatched generation or an explicit phase on
   these notices invokes full C4 even from idle. Keep the last accepted
   clock, route to stock, discard drafts, selection, notices, clearance
   and live claims, and latch **Unavailable**. Preserve the hazard
   independently of acceptance. Neither a release, a setting change
   nor a count of zero clears a warning. Require verified drain,
   independent `FOCUS_CLEAR` for a stock focus conflict, fresh manual
   clearance on the current mount in settled stills, explicit restart
   and fresh position evidence. Never auto-arm on correction or wake.
5. **C5. Bound the state.** Retain only the latest valid levels, validity
   and conflict flags alongside the shared clock and existing key table.
   Keep no bracket or touch key, frame history, extra input clock or
   deferred replay. Invalidate samples on context loss. Only a verified
   queue drain at sleep permits input clock reset.

**I.** The focus notice and precedence are proposed UI choices.
Observe changes before dispatch, including consistency corrections,
recall and lens eligibility transitions. A poll or post-write callback
alone can miss Off → On → Off. Without complete coverage keep Snap
unavailable.

### Physical gates

**U.** No camera was used. A separately authorized stock test on E122
3101 with the first-generation 17 mm f/1.8 should establish the following.

- Record actual lens support, selectable switches, drive and mode,
  426, 427, EVF pad, panel and application state where observable.
  Compare P/A/S/M and allowed single, self and continuous settings,
  general bracket Off, general On with focus Off, and focus On.
  Record disabled combinations explicitly. Keep panel Off and no
  contact as controls. Separate idle observation from physical shutter
  initiation of a bracket series.
- With 427 Off, compare fresh touch, long hold, tap, double tap,
  release, slide, flick and missed hits with a pending gesture across
  panel changes, zoom, recall, interrupt and sleep. Check both ends of
  transitions into and out of bracket shooting. Correlate ordered
  gesture, status, receiver, AF, shutter and image evidence where
  available. Missing internal evidence leaves that mapping open.
- Use [manual reference frames](physical/TEST-PLAN.md), a fixed body
  and depth targets. Compare MF focus planes frame by frame without
  contact against a bracket-Off series. Check completed and interrupted
  bursts, clipping, movement after Off, delayed callbacks and final
  focus after drain. Separate focus shift from AF and subject motion.
  Before any later Snap acceptance require evidence of exclusion before
  motion and exposure, with lost ordering and stale arrivals covered.

### Reproduce the bracket supplement

**V, GNU.** Use the same three pinned inputs [listed above](#reproduce-offline).
The [probe](touch_bracket/probe.py) reads decoded 0100 and 0106 only.
The [saved report](touch_bracket/evidence.json) has SHA-256
`ba855c8294657dbade57bc52bdab94f1a459844e5f6008791b2442a4a75672ec`.
Its 146 serial runs comprise four setup calls, 70 GUI calls, 29
application deliveries, four sequence calls, three take checks, 12
setting checks and 24 lens calls. The cap is 15,000 instructions per
run plus three separate registry builds capped at 100,000 each.
Each run records its instruction count and input hash. The existing
menu and touch fixtures supply CPU 0, stacks, warm pointers, synthetic
Mode cells and service responses. Added windows, allocations, register
inputs, modeled diagnostics, timing, locks, permissions and stop PCs
are in the probe. Any unmapped access, unexpected stop, missing
landmark or exceeded cap fails the run. There is no RTOS scheduling,
hardware access, lens submission or physical test.

```sh
python3 -B -S research/penf_snap_focus/test_touch_bracket.py -v
python3 -B research/penf_snap_focus/touch_bracket/probe.py --compare
for pc in 0x60d2e7c7 0x60d2e81c 0x60d1e69b 0x60d2fcae 0x604352f4
do
    python3 -B tools/penf_disasm.py --refs "$pc"
done
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B tools/ci_offline.py
```

### Proposed index entries

**I.** The following lines are for the coordinator. Paths are relative
to the named documents.

```md
research/penf_snap_focus/SNAP-FOCUS-STATUS.md
- [Focus bracketing](TOUCH-MECHANISM.md#focus-bracketing-with-427-off) can change the lens target with touch shutter Off. Keep Snap unavailable pending exclusion and drain.
research/penf_snap_focus/OFFLINE-PLAN.md
- Model [touch and bracket exclusions](TOUCH-MECHANISM.md#proposed-c1c5-wording-for-the-next-round) across all five implementations and oracles.
research/penf_snap_focus/README.md
- [Touch and bracket probe](touch_bracket/probe.py) covers GUI dispatch, shooting and lens requests in 146 bounded GNU runs.
RESEARCH.md
- [PEN-F 3101 touch and focus bracketing](research/penf_snap_focus/TOUCH-MECHANISM.md#focus-bracketing-with-427-off) separates 57 start, 59 cleanup and independent lens work.
ROADMAP.md
- Qualify [bracket exclusion and drain](research/penf_snap_focus/TOUCH-MECHANISM.md#physical-gates) before Snap admission.
research/penf_snap_integration/PLAN.md
- Add [ordered touch and bracket observations](../penf_snap_focus/TOUCH-MECHANISM.md#proposed-c1c5-wording-for-the-next-round) with read-only admission and withdrawal.
```
