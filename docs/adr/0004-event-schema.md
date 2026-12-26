# ADR-0004: The kit records typed, content-free events in an append-only local file

Status: accepted <!-- proposed | accepted | superseded by ADR-NNNN -->
Date: 2026-12-07 · Decider: phongtn89 · Related: [ADR-0002](0002-usage-metric-technique.md) and spec 003 (usage lines); spec 004 (`verify` record); spec 005, 012 and 013 (gates)

## Context

The kit already produces facts at its boundaries, but each one stays where it was printed. `sdlc verify` keeps only its latest record (`.sdlc/evidence/verify.json`, overwritten each run). A gate prints PASS or FAIL and forgets it. A usage line is text in a `tasks.md` Progress log. A review verdict is the first line of a report. Nothing records when a stage of the flow started or ended. So the roadmap's E3 questions have no data: how long did a feature spend in each stage, how often did a gate fail before it passed, how much rework followed a rejected review, what did a feature cost.

E3.1 asks for a schema before any code writes events (E3.2), aggregates them (E3.3) or derives lead times (E3.4). It names the event kinds (stage start and end, gate result, usage line, verdict), a file (`.sdlc/events.jsonl`), two rules (append-only, content-free) and the opt-in family (`usage`). It also names another agent runner's `stage.cost` and `gate.result` events as the model; their exact fields were not available to this ADR, so the names below follow them where the meaning is the same and say so where it is not.

The kit's constraints apply: Python 3.9 stdlib only, offline, no server or account, no conversation content copied, opt-in per project, and a fact that cannot be computed is "not available", never 0. ADR-0003 adds one more: a record must never be what makes a gate fail or pass.

One constraint is found in the code, not in the roadmap. `sdlc gate green-at-head` fails when the working tree changed since the `verify` record (`git status --porcelain`, excluding only `.sdlc/evidence`). A file at `.sdlc/events.jsonl` that every gate run appends to would make the tree dirty after the first gate, so `green-at-head` would fail on every project that turns events on.

## Decision

1. **Switch.** Events are written only when `.sdlc/config.json` has `"events": {"enabled": true}` (only the JSON `true` counts, as for `usage` and `enforce`). `events` and `usage` are independent; a usage event is written when both are on. Off means the file is never created or opened.
2. **Storage.** One file, `.sdlc/evidence/events.jsonl`: UTF-8, one JSON object per line, appended with one write of the whole line, never rewritten, no rotation in v1. `.sdlc/evidence/` is already outside the clean-tree check and already documented as local state, so the file needs no new exclusion and is not committed unless the project chooses to. In a workspace the file is the workspace root's, and each event carries its `repo`.
3. **Stage boundaries.** A new command, `sdlc event stage <start|end> <stage> --spec <NNN>`, appends a stage event; the skills call it at their own boundaries, as `sdlc-implement` calls `usage.py start` and `stop` today. Gates, `verify` and `usage.py stop` append their own events with no extra call. Stage times are never inferred from git or document timestamps.
4. **Names.** The kit uses the other runner's names where the meaning is the same and its own where it is not: `stage.start`, `stage.end`, `gate.result`, `verify.result`, `unit.cost` (one usage line; a unit is a task, bug or finding, not a stage, so that runner's `stage.cost` is not reused for it) and `review.verdict`.

## Schema (v1)

Every event is one JSON object with an envelope and type fields. Keys are fixed; a value the writer cannot compute is `null`, and the reason, when there is one, is a code from a closed list, never free text.

| Field | Envelope, on every event |
|---|---|
| `v` | `1` |
| `ts` | UTC time, `YYYY-MM-DDTHH:MM:SS.mmmZ` |
| `type` | one of the six types below |
| `spec` | the three-digit spec prefix, or `null` |
| `repo` | the workspace repo name, or `null` |
| `rev` | the full `HEAD` hash at write time, or `null` (no repository or no commit) |

| Type | Fields |
|---|---|
| `stage.start`, `stage.end` | `stage`: one of `specify`, `clarify`, `plan`, `tasks`, `analyze`, `approve`, `implement`, `review`, `ship` |
| `gate.result` | `gate`: one of the gate names; `result`: `pass`, `fail` or `error` (exit 0, 1, 2); `problems`: the number of problem lines |
| `verify.result` | `result`: `pass` or `fail`; `dirty`: boolean; `commands`: `{name: {"exit": int or null, "ms": int}}` for the names `verify` runs (`test`, `lint`, `typecheck`, `build`, `integration`) |
| `unit.cost` | `unit`: the unit id; `in`, `cache_read`, `cache_write`, `out`, `subagents`: integers or `null`; `wall_s`, `turns`: integers or `null`; `models`: list of model ids; `unavailable`: a reason code or `null`; `overlap`: boolean |
| `review.verdict` | `verdict`: `approved` or `rejected`; `findings`: the number of finding rows; `reviewed`: the reviewed head hash from the report, or `null`. Written by `sdlc gate review` when its result is `pass` |

**Content-free rule.** An event holds only: the enumerated words above, ids (a spec prefix, a unit id that passes `usage.py`'s id rule, a repo name from the config, a gate or command name from the kit's own lists, a model id), commit hashes, numbers, booleans and timestamps. It never holds a path, a command string, a problem message, a finding's text, a report's text, a branch name or anything a model wrote. A reader rejects a line that breaks the schema rather than trusting it.

**Failure policy.** Writing an event never changes the exit code or the normal output of the command that writes it. If the append fails, the command adds one line to standard error, `sdlc: event not recorded: <reason code>`, and goes on. A gate result is the same with events on or off.

**Readers.** A reader (E3.3) skips a line with an unknown `v` or `type`, or one that does not parse, and counts what it skipped. Lines are ordered by `ts`, not by position, because two processes may append at once; v1 takes no lock, as `verify` takes none.

## Consequences

- Positive: E3.2 to E3.4 get one documented input; the gate result, the verify outcome and the usage figures become history instead of the latest line on a screen; a project that keeps events off sees no change at all.
- Negative: the history is per clone unless a project commits `.sdlc/evidence/` or collects it from CI; stage times depend on the skills calling `sdlc event` (a skipped call leaves a gap that E3.3 must show as "not available", not as zero); appends are not locked, so a torn line is possible in theory and a reader must skip it.
- Follow-up: E3.2 implements the writers and the `sdlc event` command with tests in the style of spec 003 (off writes nothing; every field is checked against the content-free rule); E3.3 states how gaps are shown; the README gains an "Events (opt-in)" section next to "Usage metrics (opt-in)".

## Alternatives

| Option | Why not chosen |
|---|---|
| `.sdlc/events.jsonl`, as the roadmap row says | Every append would leave the working tree dirty, so `gate green-at-head` would fail after the first event; adding a second exclusion works but spreads local state over two places. `.sdlc/evidence/` already has the rule |
| Reuse `usage.enabled` as the switch | Couples two costs: a team may want gate history without reading session transcripts, or usage lines without an event file |
| Derive stage times from git commits and document timestamps | Commits mark when work was saved, not when a stage started or ended; analyze passes and approvals leave no commit of their own; a rebase rewrites the times |
| Hooks write the events | Hooks exist for Claude Code only and only with `enforce` on; Copilot and projects without `enforce` would have no history. Kept as a later, additional writer |
| OpenTelemetry or another tracing format | Needs a collector, and per-project enabling is not supported (ADR-0002) |
| The other runner's names and fields as they are | Their fields were not available here; the kit adopts the two names where the meaning matches and keeps its own fields. A converter can map them later |
| Store problem lines or finding text in events | Breaks content-free: problem lines name paths and report text |

## Decisions taken (2026-12-07)

All four recommendations were accepted: a separate `events.enabled` switch; the file `.sdlc/evidence/events.jsonl` (not `.sdlc/events.jsonl` as the roadmap row first said); an explicit `sdlc event stage` command called by the skills; the other runner's names where the meaning matches, with `unit.cost` for a usage line.
