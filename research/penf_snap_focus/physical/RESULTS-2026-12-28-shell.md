# Physical results, 2026-12-28 · port-23 shell reached, `lens focus b 0` read

`PHYSICAL` Stock PEN-F E122 3.1 build 3101, Panasonic Lumix G 14 mm f/2.5 II
(H-H014A). Diagnostic Wi-Fi shell enabled by `PARAMDT/CP000001.CSV` =
`Wifi shell,0xF971,1,1` (21 bytes). Mac on the camera's open network
(`192.168.0.3`, camera `192.168.0.10`), raw client, read-only commands only.

## What was blocked, and the fix

The 2026-12-26 attempt found port 23 open but mute to every query. The cause is
now known and the mute is resolved: **the shell needs the command terminated
with CRLF (`\r\n`), not LF, and sent only after its `USR>` prompt.** With LF, or
with the line written before the prompt appears, it answers nothing. Lines come
back terminated `\r\r\n`.

The listener has backlog 1 (matches [WIFI_DEBUG](../../../docs/protocols/pen-f/WIFI_DEBUG.md)):
a reconnect too close to the previous one returns no prompt and zero bytes, so
space connections ~30 s. Client used: [shell_cmd.py](shell_cmd.py) (connect,
wait for `USR>`, send the command with CRLF, read a bounded window).

## `lens focus b 0` response (selector `000b`, B0/B1 AD)

515 bytes, a fixed field block. Two captures, camera in **reposo** (playback)
and in **live view**, same lens:

| Field | Reposo | Live view |
| --- | --- | --- |
| STATUS | 00000000 | 00000000 |
| RESULT | 000000**70** | 000000**8D** |
| ZM_ENC | 00000000 | 00000000 |
| FC_ENC | 00000000 | 00000000 |
| OBJ_DST | 00000000 | 00000000 |
| AF_POS (×6) | 00000000 | 00000000 |
| POS_TIME | 00000000 | 00000000 |
| STATE | 00000000 | 00000000 |
| LD_PLS_DEF | 00000000 | 00000000 |
| RECV_LDP | 00000000 | 00000000 |
| S_AMOUNT | 00000000 | 00000000 |
| RECV_ZMENC | 00000000 | 00000000 |
| PREDICTION_INFOCUS | 00000000 | 00000000 |

The `FC_ENC`, `OBJ_DST` and `LD_PLS` names match the `lens focus` diagnostic
fields in [SF-006](../SF-006.md#lens-focus-diagnostic-arguments): physical
confirmation the diagnostic reads. Only `RESULT` changed with camera state
(`0x70` reposo → `0x8D` live view), so the diagnostic reflects state, but every
position/encoder field stayed `00000000` in both states.

## `lens focus 1003 0` (selector `1003`, D1/AD) — the position query

The D1/AD read (ASK_LD_PLS_RE, [SF-007](../SF-007.md#live-view-status-and-pulse-counts),
phase-3 step 3.2) was then run in three lens states. In every one it returned
the same 515-byte block with `STATUS = 00006508`, `RESULT = 00000000` and **every
position/encoder field `00000000`**:

| Lens state at query | STATUS | FC_ENC / OBJ_DST / AF_POS / LD_PLS |
| --- | --- | --- |
| AF settled (live view) | 00006508 | 00000000 |
| MF ring at the stop | 00006508 | 00000000 |
| C-AF actively hunting | 00006508 | 00000000 |

`0x6508` is a no-fresh-sample status, constant across all three (`0x650a` is the
state-zero callback in [SF-006](../SF-006.md#from-selector-to-transport)).

## Finding: no on-demand focus readback through a passive query

A passive `lens focus` poll never returns a live position or pulse: not at rest,
not with the lens driven to a focus stop, not during active C-AF motion. Only the
state bytes move (`RESULT` with `b 0`, `STATUS` with `1003`). This is the physical
answer to the [SF-007](../SF-007.md#pulse-counts-in-a-reused-buffer) /
[SF-008](../SF-008.md#query-timing) open question: a fresh position is **not**
produced by a passive shell query. Per SF-008 it would need a request tied to an
A3 attempt, a fresh query after A3 success and an independent stop — none of which
a poll supplies, and the qualified stop has no stock entry found. So the
command-distance → read-back-pulse confirmation loop is **not available over this
channel**; Snap confirmation stays `NEEDS-PHYSICAL` and, on this evidence, likely
open-loop.

Not killed by this: commanding by A3 distance still exists (unproven it moves).

## Lens identity is readable: `lens data lens 001` (LENS_INFO_CHARACTER)

The lens identity is **not** in the focus block, but it is readable through the
`lens` command tree, all of it read-only `display` subcommands:

```
help -> lens -> lens data -> lens data lens -> lens data lens 001
```

`lens` with no argument prints its subcommand list (`data`, `confdata`, `info`,
`dbginfo`, ... are the `display` reads; the `set`/`aperture`/`ctrl`/`mfaf`/
`mfcd`/`reset`/`lensmem`/`flash`/`timing` subcommands write or move and are out
of scope). `lens data lens` lists the `lens_info` field table (index 000..255:
`000 STATE`, `001 CHARACTER`, `004 MAKERNOTE`, ..., `255 ALL_DATA`).

Index `001` (`LENS_INFO_CHARACTER`) returned, for the Lumix G 14 mm f/2.5 II
(H-H014A), the model identity:

| Field | Value |
| --- | --- |
| ref | 24100 |
| id | 2 0 10 10 0 12 |
| name | `LUMIX G 14/F2.5 II` |
| name(HEX) | `4c 55 4d 49 58 20 47 20 31 34 2f 46 32 2e 35 20 49 49` then `00` to 32 bytes |
| zm_enc_div / fc_enc_div | 1 / c |
| zm_prm_num | 8 |
| dis_fc_enc_num | 19 |
| dis_zm_enc_num / dis_zm_num | 0 / 0 |
| focal_length_w / focal_length_t | e / e |
| serial_number | `<redacted — unit-specific>` |
| firm_version | 1120 |

`ref`, `id`, `name` and `firm_version` are model-level (identical for any copy of
this lens). `serial_number` identifies the individual unit and is redacted here on
purpose; this repository is public.

Index `004` (`LENS_INFO_MAKERNOTE`) was read too: it is **not** identity but the
lens optical-compensation data written to the EXIF MakerNote — a transmittance
table `transcmp[0..64]` (a curve from `0x59` up to `0xff` and back), `CCIb=0`,
`CCIg=0x3f3`, `CCIr=0x4f3` (colour-compensation indices) and `out_e[0..11]=0`.
Model-level, not unit-specific. So the 16-byte key reconciliation uses the
`CHARACTER` block only.

Reconciled offline (done): static analysis in
[LUMIX-STOCK-PATHS](../LUMIX-STOCK-PATHS.md#identity-and-the-panasonic-branch)
shows the stock firmware parses a mounted lens into a 2–4 byte reference, six ID
bytes (first four index the maker table, byte 0 selects the Panasonic branch) and
a 32-byte name — exactly the `ref`, `id` and `name` fields `lens data lens 001`
returns. The Snap SD record identity is 16 bytes (`<16s14H>`), a container wider
than the firmware's own key, so
[`lens_identity.sd_identity`](../calibration_loading/lens_identity.py) fills it by
a fixed convention: `reference` (4 bytes, big-endian) + the six ID bytes + six
zero bytes. For the Lumix 14 mm II that is
`00005e2402000a0a000c000000000000`, now the real BIN key in
[`measured_bin_calibration`](../measured_bin_calibration.py) in place of the
synthetic placeholder; the serial number is not stored.

The Olympus 17 mm f/1.8 was read the same way on 2026-12-29: `ref = 34100`,
`id = 0 0 16 10 0 0` (maker prefix `00 00`, the Olympus branch, not Panasonic's
`02`), `name = OLYMPUS M.17mm F1.8`, `firm_version = 1100`, serial redacted. Its
reconciled key is `000085340000100a0000000000000000`, now also the real BIN key.

The Olympus 25 mm f/1.8 and 45 mm f/1.8 were read the same way on 2026-12-30.
25 mm: `ref = 6034100`, `id = 0 0 22 10 0 0`, `name = OLYMPUS M.25mm F1.8`,
`firm_version = 1101`, serial redacted, key `005c12b40000160a0000000000000000`.
45 mm: `ref = 34100`, `id = 0 0 11 10 0 0`, `name = OLYMPUS M.45mm F1.8`,
`firm_version = 1201`, serial redacted, key `0000853400000b0a0000000000000000`.
The 25 mm is reconciled into its SD/SNAP-TEST profile (not promoted to BIN); the
45 mm identity is recorded only (its BIN drop stands). The 45 mm shares `ref =
34100` with the 17 mm and is separated by ID byte 2 (`0x10` vs `0x0b`), so the
reference alone does not disambiguate models — the Snap key carries both fields.

All four measured identities are real; the 17 mm `000` (STATE) read failed on a
short cooldown and is not needed for identity. Every captured prefix matches the
stock maker branch the static analysis predicted — see
[Captured lens identity fields vs the stock maker branch](../IDENTITY-FIELDS.md).

Testing the A3-move-plus-fresh-query path still needs a movement step and explicit
approval.

Closed after the session with the [phase-2 double check](PHASE2-SHELL-OPEN-CLOSE.md#d--close-and-verify-twice).
