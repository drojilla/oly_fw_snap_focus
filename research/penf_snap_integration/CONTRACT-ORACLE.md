# PEN-F 3101 strict input contract

The two host adapters at `a46960cf9f4befa2cfbe567cdda76bb78410e181`
agreed with each other at every comparison. **Both diverged from C1–C5
in 50,612 of 53,682 histories.** An orphan repeat can leave Ready set.
OK without a generation can commit both a different distance and a changed
shortcut assignment. Invalid input can also leave a former Snap press
consuming its later edges.

## Reproduction and scope

Run in this worktree with the unchanged adapters from the base revision.

```sh
python3 -B -m unittest research/penf_snap_integration/test_contract_oracle.py
python3 -B tools/ci_offline.py
```

The [reference](contract_oracle.py) has no imports. The [test](test_contract_oracle.py)
checks seven hand-written cases before loading the adapters in the driver.
The Git blob IDs for this run are `c2ed23850a1732bf2f3bda3dabd7cca177304bf8`
for the reference and `4870e2ed7e2fc23c977a471f4d8552dbd9646c97` for the test.
The eighth test fails on any divergence. An incompatible driver API prints
its exception and skips the comparison. Neither adapter required a skip here.
All seven reference tests passed. The standalone run failed only the
comparison. Offline CI passed through interruption ordering. Integration
discovered the same test and reproduced the same counts, with 234 tests,
one failure (the comparison) and one skip overall. It stopped before
checking the saved source digests, links or the final standalone step.
Adding the reference changes the source inventory. The saved integration
report stays unchanged pending integration with the new adapters.

This is synthetic Python execution for Olympus PEN-F E122 3.1 build 3101.
It uses no firmware image, native CPU execution, camera or optical evidence.
The physical source of generation tags, delivery order, shutter continuity
and a reliable focus reconciliation signal remain unknown.

## Reading the results

The input clock starts at 4. A valid ID is an integer from 1 through
`0xffffffff`, excluding booleans. Under C1 and C2, a rejected edge reserves
no ID, even when its sequence alone would be fresh. This interpretation
accounts for **2,541 histories with only clock differences**. In the other
48,071 divergent histories at least one routing, clearance, selection,
draft or committed setting also differed. A later edge can expose an
earlier clock difference.

A down replaces a missed hold. Continuations need a live down with the
same generation. Under literal C5, entering or leaving setup retires all
holds, including the OK or Menu that just closed it. An anomaly passes to
stock, removes clearance, demotes other Snap holds and cancels any draft.
The draft records enabled state, distance and assignment. Applying an
unchanged active distance preserves its confirmation. Fn1 dismisses a
visible Unavailable notice before retry. Fn2 cycles the preset.

Both shutter stages have synthetic focus continuity. A dial down models a
single positive detent. Dial repeats, long edges and releases are synthetic.
The two stock hold bindings use action 7 with MF profiles 0 (AEL) and 2
(AFL). The [existing lock rules](CONTROLLER.md#per-key-state-machine)
make a second AFL down before release ambiguous. Possible stock AFL
requires independent reconciliation before a switch clear can help.
No reconciliation witness is supplied. The recovery histories use a
non-lock anomaly and a fresh switch clear at 13.

## Coverage per adapter

Each adapter received 168,458 steps. There were 117,096 differing steps,
including effects persisting after the first difference. Ready remained
set on 34,704 steps where the contract required it to be absent.
The two adapters produced identical observations throughout.

| Family | Histories | Divergent |
| --- | ---: | ---: |
| All ordered pairs of 14 controls × 4 edge types in 12 starting conditions | 37,632 | 34,830 |
| 21 mutations at each of four press positions, every key and start | 14,112 | 14,034 |
| Each mutation at each of 32 positions in longer histories | 672 | 672 |
| Seeded interleavings with setup changes and controller ticks | 288 | 287 |
| Setup open, close or closing key while held | 180 | 180 |
| Sleep during a press | 168 | 168 |
| Controller tick during a press | 168 | 18 |
| Maximum sequence followed by 1 | 168 | 160 |
| Delayed release during a new press | 168 | 168 |
| Commit or cancel a valid draft | 24 | 0 |
| Invalid closing key | 60 | 60 |
| Stock AFL control | 6 | 0 |
| Two held keys, rejected ID reuse and manual recovery | 36 | 35 |

The seed is `310122`. Starts combine off, pending and ready with both
shortcut assignments and both setup contexts. Sequence mutations cover a
missing value, boolean, string, float, zero, negative, overflow, stale and
tied values. Generation mutations use the first seven plus a mismatched
ID. The four remaining cases replay an exact duplicate or deliver an
orphan up, repeat or long edge. The test prints counts for every mutation.
A history counts once even if several steps diverge. For example, the
tick group can include an already closed draft before a continuation.
Its count alone cannot attribute a failure to the controller clock.

## Minimal reproductions

These 40 groups partition all 50,612 divergent histories by the fields
that first differed and the direction of the difference. Their counts
are per adapter. The test selects a shortest generated prefix per group,
then removes earlier events while the same first difference survives.
The examples are minimal under single-event deletion with the trigger fixed.
For any full history, `compare_steps` yields both actual observations and
the reference observation at every step in `FIELDS` order.

Each start has a cleared synthetic lens, MF and 2 m. Add Fn for assigned
shortcuts and setup for an open draft. A bare key means down. Read
`UP 5` as sequence and generation 5, `UP repeat 5/3` as sequence 5 and
generation 3, and `?` as missing. A plus means the adapters kept or set a
field that should be false or absent. A minus means the converse.
`+clock` means a larger accepted ID. `distance` means a changed committed
preset. `+consumed` means the edge should have reached stock.

| Histories | Start | Events in order | First differences in both adapters |
| ---: | --- | --- | --- |
| 6,816 | off | `UP repeat 5/3` | `+clear +clock` |
| 2,568 | off | `AFL repeat 5/3` | `+clock` |
| 1,072 | off | `UP ?/10` | `+clear` |
| 2,930 | off + setup | `FN1 repeat 5/3` | `+clear +draft +clock` |
| 12 | off | `AFL 5 → open → AFL repeat 6/5` | `+draft +clock` |
| 262 | off + setup | `OK 10/?` | `+consumed +clear +clock` |
| 3,843 | off + setup | `UP repeat 5/3` | `+consumed +clear +draft +clock` |
| 564 | off + setup | `UP ?/10` | `+consumed +clear +draft` |
| 154 | off + setup | `OK ?/10` | `+consumed +clear` |
| 430 | off + setup | `FN1 ?/10` | `+clear +draft` |
| 1 | off + setup | `DOWN 5 → MAIN 6 → DOWN 7 → RIGHT 8 → OK 9/?` | `+consumed +clear distance +assignment +clock` |
| 598 | off + Fn | `FN1 10/?` | `+consumed +active +clear +clock` |
| 1 | off + setup | `UP 5 → RIGHT 6 → OK 9/?` | `+consumed +clear +assignment +clock` |
| 4 | off + Fn | `FN2 10/?` | `+consumed +clear distance +clock` |
| 7 | off + setup | `RIGHT 5 → AFL 6 → RIGHT up 7/5` | `+consumed +clock` |
| 6,529 | pending | `UP repeat 5/3` | `+active +clear +clock` |
| 210 | pending + setup | `OK ?/10` | `+consumed +active +clear` |
| 4,186 | pending + setup | `UP repeat 5/3` | `+consumed +active +clear +draft +clock` |
| 1 | off + Fn | `FN2 5 → AFL 6 → RIGHT 6 → FN2 long 8/5` | `+consumed` |
| 2,600 | pending + setup | `FN2 repeat 5/3` | `+active +clear +draft +clock` |
| 1 | off + Fn + setup | `DOWN 5 → MAIN 6 → DOWN 7 → RIGHT 8 → OK 9/?` | `+consumed +clear distance -assignment +clock` |
| 1 | off + Fn + setup | `UP 5 → RIGHT 6 → OK 9/?` | `+consumed +clear -assignment +clock` |
| 1,045 | pending | `UP ?/10` | `+active +clear` |
| 564 | pending + setup | `UP ?/10` | `+consumed +active +clear +draft` |
| 430 | pending + setup | `FN1 ?/10` | `+active +clear +draft` |
| 2 | pending + setup | `DOWN 5 → MAIN 6 → DOWN 7 → RIGHT 8 → OK 9/?` | `+consumed +active +clear distance +assignment +clock` |
| 1 | pending + setup | `UP 5 → RIGHT 6 → OK 9/?` | `+consumed +active +clear +assignment +clock` |
| 8 | pending + Fn | `FN2 10/?` | `+consumed +active +clear distance +clock` |
| 2 | pending + Fn + setup | `DOWN 5 → MAIN 6 → DOWN 7 → RIGHT 8 → OK 9/?` | `+consumed +active +clear distance -assignment +clock` |
| 1 | pending + Fn + setup | `UP 5 → RIGHT 6 → OK 9/?` | `+consumed +active +clear -assignment +clock` |
| 6,330 | ready | `UP repeat 5/3` | `+active +ready +clear +clock` |
| 572 | ready | `FN1 repeat 5/3` | `+consumed +active +ready +clear +clock` |
| 1,033 | ready | `UP ?/10` | `+active +ready +clear` |
| 2,601 | ready + setup | `FN2 repeat 5/3` | `+active +ready +clear +draft +clock` |
| 104 | ready + setup | `OK ?/10` | `+consumed +active +ready +clear` |
| 4,153 | ready + setup | `UP repeat 5/3` | `+consumed +active +ready +clear +draft +clock` |
| 544 | ready + setup | `UP ?/10` | `+consumed +active +ready +clear +draft` |
| 430 | ready + setup | `FN1 ?/10` | `+active +ready +clear +draft` |
| 1 | ready + setup | `UP 5 → RIGHT 6 → OK 9/?` | `+consumed +active +ready +clear +assignment +clock` |
| 1 | ready + Fn + setup | `UP 5 → RIGHT 6 → OK 9/?` | `+consumed +active +ready +clear -assignment +clock` |

Three additional effects occurred only after an earlier difference.

| Start | Minimal events in order | Later effect in both adapters |
| --- | --- | --- |
| off + setup | `MAIN 5 → LEFT up 17/16 → SUB 19 → RIGHT 20 → open` | Both drafts are open with different contents. |
| off + Fn | `UP 5/6 → FN2 5` | The fresh Fn2 down goes to stock after the earlier rejection used its ID. |
| off + Fn + setup | `FN1 up 8/5 → FN1 9 → FN1 11 → clear 13 → FN1 14` | Snap stays inactive when the reference starts a new attempt. |

## Proposed index entries

For `research/penf_snap_focus/SNAP-FOCUS-STATUS.md`, `OFFLINE-PLAN.md`
and `README.md` in the same directory, use the following line in each.

```md
- The [strict input comparison](../penf_snap_integration/CONTRACT-ORACLE.md) found the same 50,612 divergent histories on both host adapters at `a46960c`.
```

For `RESEARCH.md`

```md
- The [C1–C5 oracle](research/penf_snap_integration/CONTRACT-ORACLE.md) reproduces stale Ready and unintended setup commits on both PEN-F 3101 host adapters at `a46960c`.
```

For `ROADMAP.md`

```md
- [ ] Resolve the [strict input contract differences](research/penf_snap_integration/CONTRACT-ORACLE.md) on both host adapters and rerun the comparison.
```

For `research/penf_snap_integration/PLAN.md`

```md
- Compare [C1–C5](CONTRACT-ORACLE.md) over 53,682 histories and 168,458 steps per adapter, including a manual clearance after withdrawal.
```
