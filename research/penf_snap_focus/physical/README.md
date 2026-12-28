# Physical test index · Stock PEN-F E122 3.1 build 3101

Read the [test plan and approval rules](TEST-PLAN.md) before considering
any action. No camera procedure is authorized here. Keep a private
[session log](SESSION-LOG-TEMPLATE.md) for each diagnostic session.

1. Review [phase 2 · opening and closure](PHASE2-SHELL-OPEN-CLOSE.md)
   **before phases 0 and 1**. Use the Lumix 14 mm II. Send no commands.
2. Keep [phase 0 · manual references](TEST-PLAN.md#phase-0--make-a-manual-reference-series)
   and [phase 1 · stock controls](TEST-PLAN.md#phase-1--stock-controls-without-a-connection)
   disconnected. Use the [chart generator](focus_chart.py) and
   [review the results](READING-RESULTS.md) for the original 17 mm.
3. [Phase 3 · queries at rest](PHASE3-AT-REST-QUERIES.md) requires verified
   closure and separate approval for every Lumix query. The shell client is
   [shell_cmd.py](shell_cmd.py); the first reached-shell read is recorded in
   [RESULTS-2026-12-28-shell.md](RESULTS-2026-12-28-shell.md).
4. [Phase 4 · proposed Lumix movements](PHASE4-LUMIX-FIRST-MOVES.md)
   remains blocked. Never transfer findings or approval to another lens.
