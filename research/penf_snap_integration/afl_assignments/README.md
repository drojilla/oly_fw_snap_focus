# PEN-F 3101 exposure and focus lock assignments in MF

**Keep the exposure lock that stock actually requests.** At the tested
boundaries AEL and AFL are separate services. In MF the ordinary AEL/AFL
action selects **one** of them. Composite profiles 0 and 1 choose AEL.
Profile 2 chooses AFL alone. Suppressing that focus action consumes the
whole press. There is no independent AEL request on that branch to pass
through. The probes found no combined press that would justify synthesising
an exposure lock. Exposure control elsewhere, including the shutter, stays
with stock. An AFL request that reaches the service despite interception
must revoke Snap confirmation.

* [Decision rules and test requirements](SPEC.md)
* [Draft user guide](../USER-GUIDE.md)
* [English, Spanish and Japanese notices](NOTICE.md) and [mapping for every stock menu ID](NOTICE.md#stock-inventory)
* [Bounded observations](evidence.json) and [input-free tests](test_evidence.py)

Scope is Olympus PEN-F E122 stock 3.1 build 3101. Addresses below are main
CPU addresses. **S** means static code, table or 0106 schema evidence.
**N** means bounded GNU MN10300 execution with synthetic inputs. **P**
remains open for every row, including physical binding, active UI state,
exposure retention and lens response. There is no Snap implementation,
camera access or firmware output in this study.

The [offline presentation](languages.py) uses the validated value of
setting 1509. Japanese (0) and Spanish (4) select their own text. English
(1) and IDs 2, 3 and 5–33 share English notices. The [space study](../code_space/README.md#owner-language-policy-of-2026-12-22)
checks the selected strings against the active font and budgets zero
new font bytes. Verify reuse on both physical displays. If Japanese
fails that check, retain Spanish and use English for ID 0.

## Per-assignment result

The [earlier study](../coexistence_stock/README.md#focus-representations-and-aelafl)
identified six settings advertising assignment 2247 and four forced
arrows. The table below includes aliases, a fixed action and the other
absent selectors in the same 17-row lookup. All rows use the two ordinary
caller pairs below. **AE / AF** means AEL alone at MF 0 or 1, AFL alone
at MF 2. Thus each tested ordinary action is separable at dispatch, with
no exposure part on its AFL branch. **Remap** means the additional
target-AF path requested AFL without consulting the MF profile. A dash
means the target handler still classified action 7. It skipped the direct
AFL call at MF 0 and reached it at MF 2. The target handler was not shown
to provide AEL in the skip case.

| Logical source | ID → application key | Assignment setting | Ordinary | Target AF | Evidence and qualification |
| --- | --- | ---: | --- | --- | --- |
| Fn1 / Custom | 5c → 2e | 47 | AE / AF | Remap | S, N forwarded |
| Fn2 / Custom2 | 60 → 32 | 571 | AE / AF | Remap | S, N forwarded |
| Movie as shortcut | 50 → 22 | 48 | AE / AF | Remap | S, N forwarded, 535 = 0 |
| Custom4 | 68 → 36 | 49 | AE / AF | Remap | S, N direct event, injected wrapper, 535 = 0 |
| Custom5 | 6c → 3a | 49 | AE / AF | Remap | S, N forwarded alias, 535 = 0 |
| Custom6 | 70 → 3e | 571 | AE / AF | Remap | S, N direct event, injected wrapper, no direct raw row found |
| Custom7 | 74 → 42 | 571 | AE / AF | Remap | S, N forwarded alias |
| Custom10 | 80 → 4e | 573 | AE / AF | Remap | S, N forwarded |
| Lens key | 94 → 5a | 56 | AE / AF | Remap | S, N forwarded, button availability unknown |
| Control focus lock | fc → 01050006 | Fixed action 7 | AE / AF | — | S, N forwarded, physical origin unknown |
| Up | 34 → 06 | 50 | AE / AF | — | S absent, N forced |
| Down | 38 → 0a | 51 | AE / AF | — | S choice absent, N forced |
| Left | 3c → 0e | 52 | AE / AF | — | S absent, N forced |
| Right | 40 → 12 | 53 | AE / AF | — | S choice absent, N forced |
| Custom8 | 78 → 46 | 572 | AE / AF | Remap | S absent, N forced |
| Custom9 | 7c → 4a | 572 | AE / AF | Remap | S absent, N forced, injected wrapper |
| Grip Custom1 | 8c → 52 | 54 | AE / AF | Remap | S absent, N forced |
| Grip Custom2 | 90 → 56 | 55 | AE / AF | Remap | S absent, N forced |

IDs and keys are hexadecimal. Short keys have prefix `0x010000`.
Assignment settings are decimal. Forced means a synthetic return for
an absent setting or unavailable choice. These controls do not establish
a user-selectable function, grip compatibility or a physical button.
Neither the six settings nor the extra events imply 18 configurable
buttons. No general AF-ON mapping or exhaustive state graph is claimed.

### From the key to a request

* **S, N**. The probe checks the direct mapping at `0x609b50ac` and UI
  names, then reuses the [application probe](../coexistence_stock/probe.py)
  at `0x60bb6521` with the logical ID. Table `0x60dc3b04` and the original
  key logic can produce `0x0100006f`. The separate handler `0x60b990d4`
  builds `0x0100002e` with the original key as payload. Only the key
  crosses into the injected application frames. Arrows retain their
  direct form. The other direct events are wrapped hypothetically.
* **S, N**. `0x60b99139` extracts the key. `0x60b961b6` checks overrides
  via `0x60b96269`. The fixed press and release at `0x60da0cb8` return
  action 7 directly. For the other inputs `0x60b9620c → 0x60b98ee3`
  uses `0x60da1e78` and `0x60da0cd8`. `0x60b96320` reads the assignment.
  The six 0106 settings include 2247. None lists 46 or 69 directly.
  The action rows at `0x60da0db0` map 2247, 46 and 69 to 7, 8 and 9.
  Their names at `0x60da08c8` distinguish AEL/AFL, AEL and AFL.
  The arrow override is modeled off. The prior enabled control selected 33.
* **S, N**. Rows `0x60db3894/0x60db38a4` select `0x60ba4ea3/0x60ba51d7`.
  Class 2 at `0x60b961f0` leads to `0x60ba4f4f`. Table `0x60daad7c`
  dispatches action 7 to `0x60ba4f9b → 0x60ba618e → 0x60ba5f69`.
  The second pair `0x60db3d44/0x60db3d54` selects
  `0x60ba5298/0x60ba5364`. Table `0x60daaefc` dispatches 7 to
  `0x60ba52ef` and the same classifier and lock function. The third
  static caller at `0x60ba5420` can pass classes 3 or 4 for actions 8
  or 9. That caller was not executed.
* **S, N**. Detail 25 = 1 selects MF. Converted 68 combines raw MF
  lock and exposure release choices. Descriptor `0x603e0238` maps the
  first two input fields (0,0), (0,1), (1,0) to 0, 1, 2. The probe
  injects the composite at `0x60ba61ce`. These numbers are internal,
  without an established correspondence to the labels on the camera.
  Class 2 requests AEL, class 1 AFL. For 0 and 1 only, setting 2113 = 1
  changes class 2 to class 3, the AEL toggle branch. Invalid composite
  3 or 255 also returns class 2 with 2113 zero. Validate the input first.
* **S, N**. In the ordinary branch `0x60ba6089` calls clear 8 and
  `0x60ba61f5`. `0x60ba60a2` requires a nonzero result from
  `0x60b9c0c5`, then calls clear 9 and `0x60ba6276`. With a zero guard
  there is no request. The dispatcher `0x60b9bade → 0x60b9bbc4`
  reads rows `0x60da620c/0x60da6218`. Both lists call repeat and long
  key cancellation via `0x60b9bbe5/0x60b9bbf0`. Only 9 adds end-preview
  via `0x60b9bc13 → 0x60ba7c60 / 0x60ba7ca1`. The probe executes
  these lists with idle repeat, empty held state and preview option
  679 zero. A busy preview, other guards or effects inside omitted
  helpers could change the result. AEL alone cannot certify clearance.

### Changing an Fn assignment

**Static, stock 3101.** The current setting selects an action independently
of the held-key array. The [probe](probe.py) checks these main CPU tables.

| Source | Application key row | Index | Selector row | Decimal setting |
| --- | --- | ---: | --- | ---: |
| Fn1 | `0x60da2210` | 15 | `0x60da0cd8` | 47 |
| Fn2 | `0x60da2260` | 16 | `0x60da0ce4` | 571 |

Both settings point to the same 24 choices at relative offset 4816 in
the enumeration table of the 0106 parameter resource. Its first entry
is 2247 (`MODE_AEL_AFL`) and its last is 2000 (`MODE_INFO_NULL`). The
ordinary action column at `0x60da0db0` maps 2247 to 7. The row at
`0x60da0da4` maps 2000 to 0. Both rows have 69 in the alternate column.
The [target-AF path](#other-callers-that-reach-afl) can therefore still
request AFL even with the null choice. Check the effective context before
giving Snap a shortcut.

**Modeled execution.** The ordinary lookup receives a supplied setting
value at the call at `0x60b96472`. The held-action array records a press
separately. The [virtual adapters](../CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts)
remove a registered lock only on explicit evidence of an assignment
change with the button up. They infer no change from an unlock or sleep.
The menu write path, physical button identity, exclusivity across contexts
and assignment lifetime on a real body remain unverified.

Run `python3 -B -S research/penf_snap_integration/afl_assignments/probe.py --compare`
from the repository root. The [saved report](evidence.json) pins main
SHA-256 `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`
and 0106 SHA-256 `be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d`.
The resource begins at decoded 0106 offset 20710368 and spans 272896 bytes.

### Press and release

**N**. Through `0x60bb90f0` the shooting table `0x609a48b8` resolves
AEL slot +0x54 to `0x60737728` and AFL +0x4c to `0x60737115`. On calls
at `0x60ba620c/0x60ba628d` the argument is 1. The off calls at
`0x60ba6250/0x60ba62d0` pass 0. No opposite setter was observed in a
stable press/release pair. These runs check each service call site and
argument, supply a result, and continue through the caller.

On a modeled zero result `0x60ba5562 → 0x60ba54f4` records action and
press key in the 12-entry array at `0x619a8d24`. Momentary AEL uses
slot 1 and AFL slot 2. With result 1 neither press records the pair.
The probe compares all 96 bytes and supplies only that array to a new
release frame with the corresponding key +1. `0x60ba55e8` matches the
action and translated release via `0x60b98c81 → 0x60b992c8`. A match for
7 causes a **fresh** profile read at `0x60ba5236` or `0x60ba53a5`.
`0x60ba611a` selects the matching off helper and `0x60ba5586` clears
its slot. Failed and denied presses produce no matching unlock.

**Changed-profile control, N**. On the first pair of handlers, switching
0 → 2 between edges instead requests AFL(0) and leaves the AEL slot
intact. Switching 2 → 0 requests AEL(0) and leaves the AFL slot intact.
This reproduced for all 18 inputs. It does not show that the real camera
can change the profile mid-press without other cleanup. It does rule out
modeling a release by consulting only the new profile.

Class 3 at `0x60ba5f9d` separately queries shooting +0x58. Modeled 0
requests AEL(1), modeled 1 requests AEL(0). The end clears slot 1 and
the injected release takes the early return. The toggle controls use
zeroed output cells for 1106 and 1105 and a zero +0x2c0 query result.
They cover each non-forced input. Setting 44 equal to 1 instead maps
2247 to 46 at `0x60b9647a`, giving action 8 and class 3 for the nine
configurable inputs. With 44 zero and `0x6160a854` set, the same
lookup selects 69, action 9, which reaches AFL even without reading
the MF profile. The second handler uses class 4 at `0x60ba60e7` for 9.

### A hold and a toggle on different keys

**N. The two keys share the held-action slot. Whether the hold updates
the level read by the next toggle in time remains unknown.** The
[two-key probe](two_keys.py) carries all 96 bytes from the first press
to the second in fresh frames of the direct handler at `0x60ba4ea3`.
The fixed logical key `0xfc` uses action 7, profile 0 and setting 2113
zero. AEL(1) with a modeled successful result puts its key in slot 1.
Releasing it alone requests AEL(0).

With the first key still held, logical Fn1 (`0x5c`, setting 47 = 2247)
uses either action 7 with 2113 changed to 1 or action 8 with setting
44 = 1. The latter conversion does not apply to the fixed key. These
are supplied settings. Simultaneous physical assignments are unverified.

| Getter flags at `0x618658c0` | Getter `0x607375fc` | Fn1 request for either action | Slot 1 after Fn1 | Release of either key |
| --- | ---: | --- | --- | --- |
| `0x0000` | 0 | AEL(1) | Empty | No request |
| `0x4000` | 1 | AEL(0) | Empty | No request |

Both results use the same initial held array. The [four cases](two_keys.json)
execute the getter separately with synthetic flags and pass its result
back at the checked call site `0x60ba6038`. The two release frames
return early at `0x60ba51fe`. In a control with a second hold, slot 1
changes owner. The first release leaves the array intact and the second
requests AEL(0). The experiment reuses the assignment and sleep window
hashes, call models, instruction limits and wire traps. It omits delivery
of the hold's [shooting event](#independent-shooting-operations) to the
flags word. A successful request alone cannot predict a second key's
getter result. The [virtual controller](../CONTROLLER.md#focus-conflicts-and-exposure-uncertainty)
therefore leaves that toggle direction unknown.

### Sleep and the AEL toggle

**N.** With modeled message delivery, stock sleep clears the same bit
that the toggle reads. The [sleep probe](sleep.py) repeats the getter
before and after the write. The [four cases](sleep.json) use a synthetic
flags word at `0x618658c0`. With the take-control check returning 1,
shooting slot +0x58 (`0x607375fc`) reaches `0x606d45e1`, `0x606c251e`
and `0x60305172`. The last routine queries selector 17 at `0x6023966b`.

| Initial word | Getter | Sleep request | Word at stop | Getter on replay |
| --- | ---: | --- | --- | ---: |
| `0x0000` | 0 | None at this branch | `0x0000` | 0 |
| `0x4000` | 1 | Queue `0x68`, selector `0x2b` | `0x0000` | 0 |
| `0x8000` | 0 | None at this branch | `0x8000` | 0 |
| `0xc000` | 1 | Queue `0x68`, selector `0x2b` | `0x8000` | 0 |

1. The [sleep event](../coexistence_stock/README.md#sleep-display-and-playback)
   reaches `0x606f6338`. Starting there, `0x606f0862` calls the same
   getter helper. When clear, execution stops at `0x606f0878`. When set,
   `0x606c2fdf` rechecks AEL and calls `0x6030b342` at `0x606c2ffe`.
   The synchronous operation reaches `0x6006d323` with the queue and
   selector above and parameter words 2 and 8.
2. **S.** The listener at `0x601c9495` uses the queue ID at `0x6004116a`,
   prepares the state pointer and calls `0x601c94fb` at `0x601c94f4`.
   **N.** A separate frame supplies the saved send arguments, relocated
   parameters and an empty message at `0x6006d370`. Stop at `0x60069429`
   and pass the message to `0x601c94fb`. The table at `0x601ca774` selects
   `0x60238343`. Stop at `0x60238427` immediately after the flags write.
   The next getter runs in a fresh frame with that captured word.

The probe checks 22 windows in main. It supplies synthetic RAM, receiver,
stack, allocation, successful delivery and modeled calls for logging,
service lookup, take control, bookkeeping and synchronization. It uses
the [coexistence harness](../coexistence_stock/probe.py) with wire traps
and limits of 96 instructions per segment and 24 for message construction.
No scheduler, downstream exposure operation or full wake runs here.

The virtual adapters assume this sleep request completes and nothing
reasserts AEL before the next toggle. They drop the latch on sleep.
The first toggle after photo mode returns requests AEL(1). Snap stays
off. **P.** Failed delivery, wake-time changes and exposure retention
still need measurement. A real adapter needs a fresh stock reading.
An unknown AEL level prevents a toggle prediction. Focus readiness
depends on independent evidence of exclusive focus.

### Other callers that reach AFL

**S, N**. Two event rows select handlers that bypass the ordinary
guard and clear lists. The probe stops at the actual AFL wrapper with
the shooting receiver, argument 1 and return link `0x60ba628f`, or
before the next action on a negative control.

* `0x60db4484 → 0x60bafbf1` resolves 7 and class 1. It clears two
  words and calls `0x60b96aeb` before `0x60bafc36 → 0x60ba6276`.
  Profile 0 skips the request. This path already has side effects by
  the time the wrapper sees the press.
* `0x60db6a74 → 0x60badc80` is labelled for target AF. With 44 zero,
  `0x60b962fa` sets `0x6160a854` **before** lookup. For selectors with
  conversion enabled the third table column can now choose 69.
  Action 9 or action 7 with class 1 reaches `0x60badce1 → 0x60ba6276`.
  The flag is still high at the stop. Static cleanup at `0x60badd29`
  calls `0x60b96305`. There is no demonstrated exposure component here.
  For arrows and the fixed action, profile 0 stops at `0x60badd16`
  before further lookup. No claim is made about that continuation.

The six advertised selectors have the same intersection between their
0106 choices and the remap-to-69 rows. In this context **each** of the
following reached AFL(1) on each of the nine logical keys using those
selectors. The block applies only when the shortcut would actually
request AFL. Each underlying function remains available in its usual context.

| Setting value | Function before the target-AF remap | After remap | Class |
| ---: | --- | --- | --- |
| 22 | RAW | AFL alone | S, N |
| 84 | One-touch white balance | AFL alone | S, N |
| 88 | AF/MF switch | AFL alone | S, N |
| 106 | Exposure preview | AFL alone | S, N |
| 473 | HDR bracketing shortcut | AFL alone | S, N |
| 605 | Bracketing menu | AFL alone | S, N |
| 2000 | No function | AFL alone | S, N |
| 2111 | Test shot | AFL alone | S, N |
| 2134 | AF home | AFL alone | S, N |
| 2247 | AEL/AFL | AFL alone | S, N |
| 2268 | Live View magnification | AFL alone | S, N |
| 2351 | Finder level | AFL alone | S, N |

### Independent shooting operations

**N**. The two wrappers were entered separately with 0 and 1.
`0x60737773` passes the argument to `0x606dab2d` and `0x60737160`
to `0x606dabf5`. Independent operation frames supply a synthetic
receiver. The AFL case changes its +8 word and calls `0x606b74b2`
with index 1 before allocation. The tested AEL prefix leaves both
markers unchanged. Each case requests 36 bytes. Supplying an allocation
and a zero sender token reaches the stock event constructors
`0x606bf9be` (AEL) or `0x606bf9ed` (AFL). At `0x606f11e8` the
types are respectively `0x4028` and `0x4029`. In both operations the
word at +32 is **0 for on and 1 for off**. Do not copy the wrapper
argument directly into the event. Delivery and the other operation
branches, including touch AF and recording, are outside this result.

## Reproduction

Run at repository root with Python 3.12. The first command works with
the checkout alone. For the native comparisons, supply the decoded 0100, 0101 and
0106 components and the [pinned GNU engine](../../penf_snap_focus/penf-build-verified.json).
Without `--compare` the probe prints JSON to standard output. Comparison
verifies the saved windows and the complete generated report byte for byte.

```sh
python3 -B -S research/penf_snap_integration/afl_assignments/test_evidence.py -v
python3 -B -S research/penf_snap_integration/afl_assignments/probe.py --compare
python3 -B -S research/penf_snap_integration/afl_assignments/sleep.py --compare
python3 -B -S research/penf_snap_integration/afl_assignments/two_keys.py --compare
python3 -B -S research/penf_snap_integration/code_space/test_evidence.py -v
python3 -B -S research/penf_snap_integration/code_space/probe.py --compare
python3 -B -S research/penf_snap_integration/coexistence_stock/probe.py --compare
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

| Input or result | SHA-256 |
| --- | --- |
| Stock container, [provenance](../../penf_snap_focus/firmware-decode-manifest.json) only | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| 0100 main mapped at `0x60021020` | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| 0101 OSD | `e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e` |
| 0106 including the settings schema | `be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d` |
| GNU MN10300 runner | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| `evidence.json` | `088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070` |
| `sleep.json` | `905b849a26704601325c0ceacbeafa45037fdd63eeef59f8228f3f441d73afeb` |
| `two_keys.json` | `3a63ee8c72ff01a3fc68c2a5d90daabc7ccca8100cf32bfe51a612911a8ab14c` |

The [probe](probe.py) saves 77 half-open windows and ordered simulator
input digests covering region hashes, registers, stops and limits.
It includes 18 logical callbacks, 209 press/release pairs, 36 additional
changed-profile releases, 158 alternate handler cases, two invalid
classifications, four service cases and [105 language cases](NOTICE.md).
The stock report retains both menu orders and every font pair. The
[separate measurements](../code_space/evidence.json) record the notice
mapping, byte counts and verified Japanese code points. Reproducing
that study also requires decoded component 0102.
The [settings schema](../coexistence_stock/probe.py) starts at decoded
0106 offset 20710368 and spans 272896 bytes. For static inspection use
the GNU MN10300 opcode tables in the runner or the following commands
with a local GNU MN10300 objdump.

```sh
python3 -B tools/penf_disasm.py --refs 0x60ba6276
python3 -B tools/penf_disasm.py --objdump /path/to/mn10300-elf-objdump --start 0x60ba5f69 --stop 0x60ba634f
python3 -B tools/penf_disasm.py --objdump /path/to/mn10300-elf-objdump --start 0x60d1cbcc --stop 0x60d1cdad
```

The coexistence harness checks modeled call sites, targets, return
links, stack changes and specified d0 arguments. It preserves captured
RAM and other registers and supplies d0. This omits callee side effects
and register clobbering. The fixtures model diagnostics, getter values,
eligibility and key checks, resets, guard and shooting results, release
follow-up, service context, synchronisation, allocation and sender token.
The ordinary operation tests assume zero for the service guards,
including queries 6 and 5. No state-table scheduling or physical
exposure, motor, optics or display is modeled. Limits per segment are
2,000 instructions by default, 5,000 for the application callback,
12,000 for releases, 200 after allocation, 32 for order selection and
1,000 for load steps. Unexpected destinations, faults, unmapped
accesses or exhausted budgets fail the probe. The inherited wire traps
remain active. No unmodeled hardware access occurred in the saved runs.
No hook, writable camera memory, safe actuator behaviour or physical
AEL performance can be inferred from these stops.

## Proposed index lines

The coordinator can update the remaining shared indexes with the
following lines. Replace the old preview totals and translation task.

`research/penf_snap_focus/SNAP-FOCUS-STATUS.md`

```md
| SF-013–016 | The [controller](../penf_snap_integration/CONTROLLER.md#differential-evidence) passed 548 scenarios and 7,242 events. The [preview](../penf_snap_integration/README.md#lcd-and-evf) covers 132 frames and 264 views, including English, Spanish and Japanese notices. |
```

`research/penf_snap_focus/OFFLINE-PLAN.md`

```md
- Check [notice language selection and glyph coverage](../penf_snap_integration/PLAN.md#notice-languages-digest-changes) with `python3 -B tools/ci_offline.py afl_assignments` and `python3 -B tools/ci_offline.py code_space`.
```

`research/penf_snap_focus/README.md`

```md
- [Notice languages](../penf_snap_integration/afl_assignments/NOTICE.md) use Japanese for ID 0, Spanish for 4 and English for every other stock menu ID.
```

`ROADMAP.md`

```md
- [ ] Check both [lock notices](research/penf_snap_integration/afl_assignments/NOTICE.md) in English, Spanish and Japanese on LCD and EVF. Verify English fallback and icon legibility. If stock glyph reuse fails for Japanese, drop only Japanese.
```
