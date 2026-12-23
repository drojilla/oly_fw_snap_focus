# Lumix 14 mm II on the stock PEN-F 3101

**For the 24 December 2026 review.** Olympus PEN-F E122 stock 3.1 build
3101 distinguishes a Panasonic family during setup and Live View. **No
Panasonic ban or requirement for a physical MF clutch was found** in the
three diagnostics. Lens identity can still affect A3 through MF state.
The body can silently drop a request, or return an error before a lens
could respond. Actual support on the Panasonic Lumix G 14 mm f/2.5 II
(H-H014A, owner-reported firmware 1.1, no clutch) remains **unknown**.

The [O07 reports](EXTERNAL-EVIDENCE.md#evidence-from-other-bodies-and-lenses)
concern other Lumix lenses on another body. The 14–140 zoom is different
from this prime. Neither a cause for those failures nor a stock 3101
reading of this lens's ID is available. The [owner's identification](PHASE0-PLAN.md#evidence-and-open-owner-decisions)
does not supply the six ID bytes or the flags below.

## What changes for the review

Phase 2 remains open and close only, **no commands**. The proposed
Lumix-first diagnostic trial differs from the 17 mm first order in
[L1 and the phase gates](PHASE0-PLAN.md#l--other-lenses). Record that
exception explicitly in any separate review. Keep the 17 mm acceptance
and calibration order independent. No change to tokens or jump order is
indicated. **Do not treat the five targets as an automatic sequence.**
Stop at the first uncertain result. In particular, a failed D1 query
leaves the proposed feedback method unqualified for phase 4.

The [owner's gates](physical/TEST-PLAN.md#approval-for-later-phases)
still apply to each access, query and motion decision. A verified exit,
independent observer, safe travel range, abort method and recovery
procedure remain open. No emergency stop is established. This report
does not clear phases 3 or 4.

### Risk table

The query labels below abbreviate `lens focus b 0` and `lens focus 1003 0`.
These are possible callback fields from the body when output is enabled.
All numbers in the output column are hexadecimal. Sample values come from
synthetic replies. No lens output or prompt was observed.

| Phase and observation | Possible output and meaning | Decision for this lens |
| --- | --- | --- |
| 3 · `b 0` (`000b`, ASK_LD_PLS) | `STATUS 00000000`, `RESULT 0000007D` with a supplied word of 125. Only the low word is returned. No D1 pulse update here. | Compare against the no-query control. End this observation for review. A number alone cannot qualify feedback or authorize the other query. |
| 3 · `1003 0` (ASK_LD_PLS_RE) | `STATUS 00000000`, `RESULT 0147007D` in the four-byte example. Pulse candidate `007D` is the low half. The upper half contains two other bytes. | Require an independent stationary observation, current request identity and four actual reply writes. **Stop** on movement, uncertain delivery, old or partial data, or an unexplained result. |
| 3 · D1 rejected locally | `STATUS 00006508` when both queue fields are clear in the idle fixture. A successful `b` can coexist with this outcome. | **Stop**. Record a possible body refusal. No evidence of lens rejection. Do not retry to catch a different queue state or substitute another selector. |
| 3 or 4 · Other errors | `00006505` can be a queue conflict. `0000650A` can be a body state rejection after packet construction. `00006C21` and `00006CF0` are examples from [transport and retry controls](SF-006.md#a3-retries). | **Stop** on any nonzero status. Discard result fields. Stock can retry internally. A final success can hide earlier attempts. |
| 3 or 4 · Zeros or silence | `STATUS 00000000` and `RESULT 00000000` can occur **without a packet** or after a supplied zero reply. No callback text, help only, a lost session or a timeout leaves delivery unknown. | **Stop** on ambiguity. A zero pair cannot distinguish suppression, stale data and a zero reply. Do not resend or infer that the lens is stationary. |
| 4 · Finite A3 | For a 2 m request and a matching reply word, `STATUS 00000000`, `RESULT 00000190`, `OBJ_DST 00000000`. No particular reply word is guaranteed. | **Stop** on missing, unexpected or repeated motion, wrong direction, uncertain stop, excessive delay, missing fresh feedback, a miss or ambiguous optics. An echo cannot clear the next jump. |

Any identity loss, abnormal camera behavior or unreviewed access ends the
trial. Preserve the last action, complete output and timing privately.
Follow the approved abort and phase 2 teardown plan. Even consistent
motion and a sharp image apply only to that lens, session, target and
approach. **No success or failure transfers to the 17 mm**, including
query safety, pulse interpretation, limits, timing or calibration.
All seven presets remain unavailable.

## Identity and the Panasonic branch

Addresses are CPU addresses in the decoded main image. Offsets below
refer to the full main lens descriptor pointed to by `0xa1c40090`.
The following paths are static unless a modeled observation is identified.

* **Identity.** Type 5 setup requests at `0x6015678d..0x601567bd` and
  `0x60157a4d..0x60157a7e` select `0x20` and `0x40`. With a successful
  buffered reply, `0x60174d81` routes them via `0x60174e7e → 0x60161325`
  and `0x60174f5c → 0x60163afa`. The two parsers read a two- or four-byte
  reference field into `+0x23c`, then copy six ID bytes from reply offset
  2 or 4 to `+0x240` at `0x60161354` or `0x60163b2f`. The next 32 bytes
  go to `+0x246`. The diagnostic at `0x60168285..0x60168301` labels ID
  and name. The [existing metadata probe](clutch_source/README.md#from-a-lens-response-to-a-level)
  executes the `0x20` ID copy. Neither probe executes a complete mount.
* **Maker evidence.** `0x6016371f` returns the ID pointer.
  `0x60163a11` recognizes leading bytes `02 00` or `03 00`. At
  `0x60158b27..0x60158b4e` this selects type 5 mode `0x53`, explicitly
  labeled `M_DATA_PANA` at `0x601b84fa`. Its callback at `0x60174f6a`
  reaches `0x60164584 → 0x60164599`, storing the halfword from reply
  offset 2 at `+0x85b4` and updating flags at `+0x2114`. A separate
  setup path at `0x60156bd0 → 0x60164617` also tests the next ID word.
  This supports a family predicate. A unique H-H014A ID, the division
  of these prefixes between products and a universal maker map were
  **not found**.
* **Status variants.** `0x6016372c` requires that family and bit 0 at
  `+0x2114`. This selects setup `0x22` over `0x21` at `0x60156c18`
  and Live View `0x54` at `0x601802e9` (label `M_STATUS_LV_PANA` at
  `0x601b8539`). Otherwise Live View uses `0x51` for nonzero private
  count at `+0x856c`, or `0x45` for zero. The `0x54` callback at
  `0x60174e02..0x60174e53` supplies mode 6 to `0x601651c7`. The
  diagnostics at `0x6016a4ca..0x6016a661` distinguish PANA private
  fields from OLY function flags and status. In particular the latter
  use `+0x8574` and `+0x85bc` for index 1. Their real contents with
  this Lumix are unknown.

## Which requests reach the worker

The four-token handler `0x60166ab1` installs `0x60166b45` and calls
`0x6017bc8b`. This selects the asynchronous callback `0x6017bcea`.
Type 3 passes through `0x6015c32b → 0x6015c579 → 0x60170610`. The
earlier [synchronous probe](SF-006.md#from-selector-to-transport)
skips the queue at this boundary. The new [queue probe](clutch_source/focus_queue.py)
executes it with synthetic inputs.

1. **Common early return.** For these requests the dispatch byte at
   `+0x0c` is zero. At `0x60170696..0x60170766`, a disabled primary
   channel, missing main descriptor or active override can take the
   local path at `0x601708e6`. The flag read at
   `0x601708b3 → 0x6015ed8b` (`0x6184d81c == 1`) can do the same.
   The helper `0x60170baa` clears the type 3 result and stores status
   zero at `0x60170c45`. The callback runs via `0x601708f5 → 0x60170ba5`
   before any packet builder. Later fields outside the cleared region
   are unreliable.
2. **MF suppression.** `0x6017076d..0x60170825` takes that same zero
   return for selector 3 when either the low byte of `0xa1c3fe02`
   equals 1, or all three conditions hold together — `0x6184d740 == 1`,
   bit 29 clear at `+0x85bc` and bit 28 set at `+4`. The selector range
   1 through 7 includes A3. Neither `000b` nor `1003` is in any of
   the suppressed ranges. The separate `+0x224` bit test at
   `0x6017084d..0x601708b3` concerns selectors `0x61/0x63`.
3. **Indirect ID effect.** Setup at `0x6015d261..0x6015d271` calls
   `0x6015d04d`, `0x6015d195` and `0x6015e5eb`. The first requires
   two leading zero ID bytes (`0x601639e1`), a matching channel predicate,
   channel at least `0x110a` and bit 29 at `+0x8574` to clear
   `0x6184d740`. Otherwise the two bytes at `0x6184d740/741` become
   1 and 0. Only the cleared branch reads setting `0xf8c1`. The last
   helper derives `0xa1c3fe02` from channel, the second byte and state
   bit 28. [Steady updates](clutch_source/README.md#from-a-lens-response-to-a-level)
   can refresh these values. No physical clutch position can be inferred
   from the flag alone.

With channel `0x110a`, state `0x10008000` and both bit-29 inputs set,
the modeled `02 00` prefix suppressed A3. Prefix `00 00` with the
setting held at its initial value reached submission. Clearing the
capability bit in the latter case restored suppression. With state
`0x8000`, A3 reached submission even with `02 00` and no such capability.
The actual state of a clutchless lens is unmeasured.

### Queue conflicts

`0x6017092e → 0x6017615f` classifies `0003/000b` as 0 and `1003` as 2.
With no active request at `0x6184e0b8`, busy byte `0x6184d6b1` clear
and earlier gates passed, the following results were reproduced.

| Halfwords at `0x6184e05e / 0x6184e060` | `0003` and `000b` | `1003` |
| --- | --- | --- |
| 0 / 0 | Worker | `6508` |
| 1 / 0 | `6505` | Worker |
| 0 / 1 | `6505` | `6505` |

The decision at `0x60170950..0x60170a13` reaches dispatch at
`0x60170a31` or a local error at `0x60170ab1` or `0x60170b4c`.
These errors set status without refreshing the result. The synthetic
allocation marker survived into the print arguments. Neither physical
queue state nor its duration is known. **No fixed ordering of these
three selectors guarantees delivery.** The separate recurring D1 builder
at `0x60180505` also tests request flag, presence and `0x6184e486`
before the queue. Its callback `0x60180591` can refresh MF. The shell
uses a different parent callback.

## Distance and transport

[SF-006](SF-006.md#lens-focus-diagnostic-arguments) documents bare
hexadecimal millimetres. In the proposed `lens focus 0003 000007D0`,
the last token means 2000 mm. The token `2000` would mean 8192 mm.
`0x6017bcc1..0x6017bce0` divides the signed value by five toward zero
and retains the low 16 bits in **5 mm units**. `FFFFFFFF` maps directly
to the infinity sentinel `ffff`. Neither a lens table nor a minimum check
participates. The owner's finite sequence has these encodings.

| Target | 2 m | 1 m | 2 m | 3 m | 2 m |
| --- | --- | --- | --- | --- | --- |
| Argument to `0003` | `000007D0` | `000003E8` | `000007D0` | `00000BB8` | `000007D0` |
| A3 field | `0190` | `00C8` | `0190` | `0258` | `0190` |

**Missing characteristics.** The `0x20` and `0x40` parsers cap the
row count at `+0x266` at 32. The loops at `0x60161510..0x60161531`
and `0x60163d3e..0x60163d5f` skip the final column for zero rows.
The diagnostic reads [dst_min](PERSISTENCE-AND-PRESETS.md#what-the-17-mm-reports)
at `+0x28e + 16 × row`. Its units are unknown.

After a successful `0x20` with the main channel enabled,
`0x601567f5..0x60156814` selects a source for another set of rows at
`+0x1c70` with a 36-byte stride.

* Below channel `0x1300`, `0x6015680c → 0x60161b0c` searches 19 entries
  at `0x601b1b78` using the first four ID bytes. The high half of each
  key holds the prefix. One entry each has `02 00` and `03 00`. Nothing
  identifies either as the H-H014A. No match skips the copy and the
  call to `0x6016376d`.
* From `0x1300`, `0x60156880` requests type 5 mode 7. A buffered success
  reaches `0x60174e8b → 0x6016162e`, which reads the row count from
  `+0x266` and fills the rows from the reply. Zero rows skips the loop
  but still calls `0x6016376d`. The branch depends on channel. It does
  not establish a retry with a built-in table if the lens fails to reply.

No use of either table for the A3 conversion, alternate scale or
fallback distance was found. The diagnostic ran with both tables
unmapped. This does not model a missing or truncated mount reply.
Setup can fail before the diagnostic, and lens-side conversion, refusal,
clamping and physical travel remain unknown.

The [verified table](check_focus_landmarks.py) at `0x601bd3d0` selects
`0x60172268`, `0x60172290` and `0x6017230b` respectively. A3 and
the first AD use B1 when `0x601636db` accepts the channel
(`!= 0x0b0a` and mask `0x000a` nonzero) or `0x60161313` returns a
nonzero channel flag. Otherwise they use B0. Type 5 modes 1 and 9
feed those inputs via `0x601627b5` and `0x601612be`. The latter sets
the channel 0 flag at `0x6184e01c` for reply halfwords greater than 1
and in 1..12 respectively. Other pairs leave the flag unchanged.
`0x6016108b` clears it separately. The second AD
forces D1. Both AD handlers zero the two argument bytes. No direct
maker test was found in these branches. With a present descriptor,
override off and type field zero, `0x60175f48` requires state bit 15
for all three packets. Clearing it led to `650a` before `0x60180e67`.

## Reading the shell fields

`0x60172799` handles transport completion. With success and a buffer,
`0x601727f6..0x60172859` initializes the result from the first two
bytes, zeroes the upper half and clears distance and encoders. D1/AD
also copies bytes 2 and 3. `0x601728ec → 0x60162810` writes the pulse
to `+0x26`, validity to `+0x24`, byte 2 to `+8`, byte 3 to the low
state byte and a timestamp to `+0x228`. Byte 3 bit 0 also reaches
AF STOP. Neither a timestamp nor that bit proves a new sample or a
stopped lens. [Four reported bytes can hide zero writes](SF-007.md#pulse-counts-in-a-reused-buffer).
The separate type 6 D1/00 path at `0x601751ef` leads via `0x601752be`
to a D2 follow-up at `0x60175319`. Its callback `0x601753a4` calls
`0x60162968` at `0x60175400`. It is outside these three diagnostics.

`0x6017bcea..0x6017bd69` copies the result unchanged. The diagnostic
at `0x60166b45..0x60166c26` prints STATUS, RESULT, ZM_ENC, FC_ENC,
OBJ_DST and other generic fields including AF_POS and RECV_LDP.
Only the first five calls were checked dynamically. `0x6002331e` can
suppress output when `0x615fc818` is zero. Its two formatting paths
use eight uppercase hexadecimal digits (`0x60027b10` or format at
`0x601c102c`). No Panasonic-specific error text was found here.
The [synchronous millimetre conversion](SF-006.md#actual-copy-and-return-value)
at `0x6017bc27` is bypassed by the shell. A matching raw RESULT may
come from an old or partially updated buffer. The independent Live View
`obj_dst` estimate and the physical sharp plane remain separate.

See [round 56](../penf_snap_integration/ROUND-56.md) for hashes,
reproduction commands, simulator assumptions and verification counts.
