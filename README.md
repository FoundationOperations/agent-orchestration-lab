# Agent orchestration lab

**Does approval survive a change to the plan?** In this model, a new draft always needs a new review. Replay a fictional handoff between four agent roles and a human to see exactly where an old approval stops working.

![A revised draft returns to review. The original approval cannot authorize the new draft.](handoff.svg)

## The case

A scheduling assistant prepares a reminder for a morning appointment. A reviewer checks the time and a human approves the wording. Then the planner switches the appointment to the afternoon. A worker has already queued the morning reminder.

I wanted a test that would catch two different mistakes. A worker might run the old draft after the change, or it might run the new one under the old approval. The first requires checking **which revision** the worker saw. The second requires checking **which steps** the revised draft completed.

The journal below records decisions only. All examples are synthetic. The tool reads a file or standard input and prints a result. It never sends a reminder, calls a model or connects to a service.

## Replay the example

Use Python 3.10+ from this directory. No packages or credentials are needed.

```sh
python3 handoff.py examples/revised.jsonl --trace
```

```text
01  r1  planner   propose    pending
02  r1  reviewer  check      checked
03  r1  human     approve    approved
04  r2  planner   propose    pending
05  r2  reviewer  check      checked
06  r2  human     approve    approved
07  r2  worker    simulate   simulated
08  r2  observer  verify     verified
verified | revision 2 | 8 events
```

Compare the two failure paths. Both commands intentionally exit nonzero.

| Command | Result | Decision |
| --- | --- | --- |
| `python3 handoff.py examples/stale.jsonl --trace` | 2 · Invalid transition | At event 5 the worker tries the previous revision while the replacement is pending. Stop before simulation. |
| `python3 handoff.py examples/failed.jsonl --trace` | 1 · Quarantined | The observer reports failure after simulation. Freeze the journal so an automatic retry cannot hide the failed check. |

## Check your own journal

Pipe one ordered task into `python3 handoff.py -` or pass a file path. Use UTF-8 JSON Lines with exactly these four fields on each line.

```json
{"seq":1,"rev":1,"role":"planner","action":"propose"}
```

- `seq` starts at 1 and increases by one per record. Gaps and duplicates fail validation.
- `rev` starts at 1 and increases by one with each proposal. Every subsequent action must match the active revision.
- The planner can replace a proposal until simulation. A reviewer may `check` or `reject` a pending proposal. A human may `approve` or `decline` a checked one. Rejection and refusal both require a fresh proposal.
- Only the worker can `simulate` an approved revision. The observer then records `verify` or `fail`. Both outcomes end the journal.

Exit **0** means the journal reached verified. Exit **1** means a valid prefix, blocked task or quarantine. Exit **2** means an invalid journal, unreadable input or usage error. With `--trace`, previously accepted steps remain visible even when a later line fails.

Run the regression suite with `python3 -m unittest -v`.

## Where the model stops

The ordering assumes a single writer. The journal trusts role labels and revision numbers. A forged approval, an edited payload under the same revision, or a competing writer could invalidate those assumptions. A real implementation would need authenticated decisions tied to immutable work, atomic version checks at execution and independent evidence of the result. This lab only checks the recorded sequence.

[Eric Diaz](https://github.com/FoundationOperations) · [Foundation Operations](https://foundationoperations.com/) · [Related case study on AI-assisted delivery](https://github.com/FoundationOperations/ai-workflow-case-study)
