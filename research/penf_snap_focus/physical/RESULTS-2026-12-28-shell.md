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

## Reading and next step

`b 0` (selector `000b`, ASK_LD_PLS, B0/B1 AD) appears to return a request/status
frame, not a live position: its encoders are zero even in live view. The live
pulse/position query in the plan is the **D1/AD** read `lens focus 1003 0`
(selector `1003`, ASK_LD_PLS_RE, [SF-007](../SF-007.md#live-view-status-and-pulse-counts),
phase-3 step 3.2) — untested here. That is the next read: `lens focus 1003 0`
with the lens active.

Still open, and `NEEDS-PHYSICAL`:

- Non-zero `FC_ENC`/`OBJ_DST`/`AF_POS`/`LD_PLS`: whether the D1/AD query or an
  AF half-press at query time populates them.
- Lens **identity** (the 16-byte token a BIN needs): it is **not** in this focus
  block. The shell command that reads lens identity is not yet known; finding it
  needs a new command and explicit approval, outside this read-only step.

Closed after the session with the [phase-2 double check](PHASE2-SHELL-OPEN-CLOSE.md#d--close-and-verify-twice).
