# The multi-agent offline research loop

This repository was built with a coordinator-and-agents workflow: one long-running
coordinator session drives many short-lived agent sessions, each working in an
isolated git worktree, and integrates their work one reviewed round at a time.
This document records that method so the research is reproducible and so the same
loop can be reused on other firmware targets.

It describes **how** the work was produced. The **what** lives in
[RESEARCH.md](../../RESEARCH.md), the [roadmap](../../ROADMAP.md) and the numbered
round reports under
[research/penf_snap_integration/](../../research/penf_snap_integration/).

## Why this shape

The target is stock Olympus PEN-F E122 firmware (3.1 build 3101). The safety rules
in [AGENTS.md](../../AGENTS.md) govern everything: work offline first; never flash,
connect a camera, publish installable firmware, or touch boot/update/calibration
paths without explicit owner approval; do not invent addresses or APIs; pin hashes;
record evidence, assumptions and unknowns; keep every change on a research branch
with tests. A single agent editing one checkout cannot honour those rules at scale:
parallel work collides, context is lost between sessions, and an unreviewed change
can quietly break a pinned digest. The loop exists to make the safe path the easy
path.

## Roles

- **Coordinator** — one persistent session. It owns the integration branch
  `research/focus-engine`, writes each round's task, launches the agents, reviews
  and verifies their output, applies the cross-document index lines, and is the only
  party that pushes to the remote. It never edits an agent's worktree except to read.
- **Round agents** — fresh sessions (Claude Opus at high reasoning effort, or Codex),
  each given one task file and one worktree. An agent studies the existing code,
  makes its change, runs the offline checks, commits inside its worktree, and reports
  back in prose with the exact index lines it did **not** apply. An agent never pushes
  and never touches the main checkout.
- **Reviewers** — for a code round, two independent read-only reviewers run before a
  change is accepted: a blind merge-checker that judges only what breaks, given just
  the commit range and nothing about intent, and a correctness code review.

## Evidence discipline

Every claim carries one of three tags, and the distinction is never blurred:

- **STATIC** — from disassembly, the firmware image or offline probes.
- **MODELLED** — from a Python model or the MN10300 native-call harness.
- **NEEDS-PHYSICAL** — only a test on the camera can confirm it.

Addresses, APIs, encodings and state layouts are only ever stated when existing
evidence establishes them; otherwise they are marked unknown and the work stops
rather than guess. Derived digests are regenerated through the engine cascade, never
hand-edited, and pinned in the round evidence so a later change that moves a byte is
caught immediately. No vendor binaries, dumps or proprietary disassembly are
committed.

## The round lifecycle

Each unit of work is a numbered round. A **code** round runs the full sequence; a
**doc-only** round skips the two code reviewers but keeps every verification step and
the link/count checks.

1. **Task** — the coordinator writes a self-contained task file: the goal, the files
   to study and reuse, what to build, what not to touch, the validation commands, and
   a reminder of the common rules.
2. **Isolate** — a worktree is created for the round's branch, with symlinks to the
   heavy read-only directories (the toolchains and the firmware analysis) so each
   agent shares one copy instead of duplicating gigabytes.
3. **Build** — the agent implements the change in its worktree, reusing the existing
   structures (the calibration types, the wire encoders, the pinned model sources)
   and inventing nothing.
4. **Integrate** — the coordinator fast-forward-merges the agent's branch into
   `research/focus-engine`, keeping history linear, after a forbidden-path check
   confirms no binary or protected path is staged.
5. **Index** — the agent lists, but does not apply, the one-line entries for the
   shared status documents (the research log, the roadmap, the two READMEs, the
   status page and the integration plan). The coordinator applies them with unique
   anchors, so the cross-document index stays consistent and every round is findable.
6. **Review** (code rounds) — the blind merge-checker and the code review run on the
   round's commit range. Findings are relayed verbatim with their severities; the
   coordinator resolves disputed findings by running the exact check rather than
   adjudicating by opinion.
7. **Verify** — the offline suite and the native comparison run to completion (see
   below). A round is not clean until every step passes.
8. **Push** — once the round is clean, the coordinator pushes `research/focus-engine`
   to the remote over SSH and watches the remote CI to green.
9. **Tidy** — the integrated worktree is removed and its branch deleted; only the
   operational branches are kept.

## Verification

The offline gate is `tools/ci_offline.py`
([OFFLINE_CHECKS.md](OFFLINE_CHECKS.md)): it runs the model scenarios, the generated
histories, the browser layout checks, the space and storage studies, the coexistence
and lock evidence, re-checks every pinned digest, confirms the published counts match
discovery, and validates every local documentation link and heading fragment. Three
MN10300 native steps — a byte-for-byte compare of the modelled native execution
against the saved reports — run through `run_focus_checks.sh --compare` with the
pinned GNU simulator; when the toolchain is present only as a read-only symlink they
are skipped, and the report says so and why the result is necessarily unchanged.
A change that touches only comments or prose cannot move a digest, so it is verified
with the link and count checks and the affected test suite rather than the full
native run.

## Isolation and resource control

- **Worktrees**, not clones: each round's branch gets its own working directory off
  the same repository, with the heavy directories symlinked in. Two agents can run at
  once without touching each other's files.
- **Load cap**: the coordinator checks the host load average before launching and
  keeps at most two heavy agent tasks plus one of its own verifications in flight, so
  the endpoint security scanner on the host does not saturate the machine.
- **Hygiene**: integrated worktrees and their branches are pruned as the work goes,
  not hoarded as per-round history; the numbered round reports are the durable record.

## What the loop does and does not give

It gives linear, reviewed, reproducible history where every round is independently
verified offline and findable from the shared index, and where the safety rules are
enforced at the integration point rather than trusted to each agent. It does **not**
substitute for physical testing: the hardest claims stay NEEDS-PHYSICAL until the
camera confirms them, and the loop's job is to take every offline question as far as
it honestly can before that point, and to mark clearly where it stops.
