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

Not killed by this: commanding by A3 distance still exists (unproven it moves),
and lens **identity** (the 16-byte token a BIN needs) is a separate unknown — it
is **not** in this focus block, and the command that reads it is not yet known.
Finding it, or testing the A3-move-plus-fresh-query path, needs a new command or
a movement step and explicit approval, outside this read-only phase.

Closed after the session with the [phase-2 double check](PHASE2-SHELL-OPEN-CLOSE.md#d--close-and-verify-twice).
