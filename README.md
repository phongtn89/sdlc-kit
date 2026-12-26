# sdlc-kit

One portable folder that sets up a lean, evidence-driven SDLC for AI coding agents (Claude Code and GitHub Copilot) in any repository. It combines:

- **Spec Kit**: the artifact chain and the analyze/converge gates.
- **BMad**: scale-adaptive depth.
- **Matt Pocock**: grilling and vertical-slice TDD.
- **Addy Osmani**: lifecycle skills with anti-rationalization tables and required evidence.
- **pstack**: a router, principles, and pause/pickup.

On top of these it keeps a few hard-won engineering rules (a decision ladder, a readiness gate, fail-safe checkpoints, evidence-based review). See [DESIGN.md](DESIGN.md) for why each piece is here.

## Status

| | |
|---|---|
| Version | **0.6.0** (see `VERSION`); unreleased changes on `main`: licence, router model-invocable, debug usage order, `sdlc verify`, `sdlc gate`; opt-in enforcement hooks (spec 006); CI template workflow (spec 007), `sdlc budget` (spec 008), must-never-happen tests and mutation script (spec 009); reviewer check commands (spec 010), a note when a reviewer uses the implementer's model (spec 011), `sdlc gate review` (spec 012), `sdlc gate scope` (spec 013), invariant, boundary and state tables in the plan template (spec 014), three checklists (`value-rules`, `ui-unmount-safety`, `ui-evidence`), abuse-case and closed-list items and a `Security` line in five templates (spec 016), eight skill steps as text in `sdlc`, `sdlc-grill`, `sdlc-plan`, `sdlc-tasks`, `sdlc-tdd`, `sdlc-implement`, `sdlc-review` and `sdlc-ship` (spec 017) |
| State | Usable. Last checked 2026-12-25 at the spec 017 merge: `sdlc lint` is clean and 741 tests pass. Install, check and uninstall are verified on a fresh repo. |
| Targets | Claude Code (first-class) and GitHub Copilot (rendered, not evaluated); see [Supported hosts](#supported-hosts) |
| Requirements | Python 3.9+, stdlib only, no network |
| Evidence | Behaviour evals in `evals/` (one fresh `claude -p` per prompt via `evals/run.py`). The recorded runs (n = 1 per arm, Sonnet 5.5 only) used private repositories, so their results are not published here |
| Experimental | The opt-in `dense` module (spec 002, `find` instead of read) is built and independently reviewed, but its paired evaluation on a real workspace is **parked** (owner decision, 2026-11-04), so the gain is unproven: don't enable it for real work. An earlier version was rejected. |

## Capabilities

- **One source, many tools.** Skills, roles, principles, checklists and templates are rendered per tool, with a lockfile (`.sdlc/lock.json`) and drift detection.
- **Scale-adaptive process.** A router (`/sdlc`) investigates, then picks track T0–T4, so a typo gets no spec and a feature gets the full chain with a human approval gate.
- **18 core skills** across the lifecycle: setup, context, grill, specify, clarify, plan, tasks, analyze, implement, TDD, debug, review, converge, ship, handoff, retro, usage, plus the router. Each has Rationalizations, Red flags and required Verification evidence. Eight of them carry a step learned in a pilot project: sweep the old wording after a rule changes, show a guard test red once, size from the write set, check whether the work is already done or someone else's, limit review rounds, compare the merge with the criteria, make published text stand alone, and settle a decision from what exists before asking.
- **5 subagent roles** with per-role model routing (`adapters/models.json`, overridable per project).
- **Workspace mode.** Install once over a folder of repos, map them with `sdlc discover` and `/sdlc-context`, and work in each repo under its own rules.
- **Optional modules.** `qa` adds test-case planning and automation skills. `dense` (experimental, unevaluated) adds a one-command lookup, `dap.py find`, over a source-pointed index of the workspace documents. A module can add rules to the always-loaded instructions.
- **Usage metrics (opt-in).** One switch in `.sdlc/config.json` records the tokens and wall time of each task, bug and fixed review finding, read from the Claude Code session transcript. See [Usage metrics](#usage-metrics-opt-in).
- **Self-checking kit.** `sdlc lint` enforces skill structure, valid `.sdlc/` references, and an unnamed-prompt eval for every skill the constitution names.
- **Safe updates.** `update` skips files edited locally; project rules live in `.sdlc/config.json`, never in kit-owned files.

## Supported hosts

| Host | Status | What that means |
|---|---|---|
| Claude Code | first-class | Skills, roles (read-only roles rendered as tool allow-lists), the usage metric and every eval result are on this host. |
| GitHub Copilot | rendered, not evaluated | Instructions, skills and roles are written to `.github/`; no eval row has run there, and usage metrics report `not available`. |

Limits found so far, not hidden:

- The Claude Code transcript format is internal to Claude Code and can change; usage metrics read it, pin a fixture, and say `not available` instead of guessing.
- `--resume` keeps the session id, so work resumed in the same session can't be told apart by id; the windows are separated by clock.
- There is no concurrency lock: two agents writing the same record at once can lose a write.

## Sharing the kit

The kit has no dependency on this machine or on any one project. To use it on another project, or to give it to a teammate:

1. Share the folder, ideally as a git repository (`git clone <url> ~/sdlc-kit`). A zip also works, but a repo gives you `VERSION` and history for `update`.
2. In the other project: `python3 <kit>/bin/sdlc install <repo>`, then run `/sdlc-setup` once.
3. To take a newer kit later: `git pull` in the kit, then `sdlc update <repo>`.

The kit is under the [MIT licence](LICENSE). `docs/adr/` holds its design decisions and `docs/contracts/` its technical contracts; neither is installed into projects. The kit was developed in a private repository: a "spec NNN" or "review" mentioned in the docs, code or tests refers to a document there that is not published.

## Install into a project

```bash
python3 ~/Projects/sdlc-kit/bin/sdlc install /path/to/repo
```

Options: `--targets claude,copilot` (default: both), `--modules qa` (and the experimental `dense`), `--force` (overwrite conflicting unmanaged files). It needs only Python 3.9+ and no network.

Then, in the project, run the `sdlc-setup` skill once. It fills `.sdlc/config.json` with the real build and test commands.

| Command | Does |
|---|---|
| `sdlc install <dir>` | Render the kit into the project and write `.sdlc/lock.json` |
| `sdlc update <dir> [--force]` | Re-render from the current kit; skips files edited locally |
| `sdlc check <dir>` | Report drift (`MODIFIED`, `MISSING`, `DRIFT`), duplicate spec numbers, and an outdated lock. Exits 1 on drift, so it can run in CI. |
| `sdlc uninstall <dir>` | Remove everything the kit wrote; keeps `config.json` and local edits |
| `sdlc next-spec <dir>` | Next free `NNN` spec prefix |
| `sdlc gate <name> <dir> --spec <NNN> [--repo <name>] [--by <name>]`, `sdlc gate review <dir> --file <report> [--repo <name>]`, `sdlc gate scope <dir> --file <scope file> [--base <ref>] [--repo <name>]` | Mechanical readiness checks. `approve --by <name>` records the human's approval with a digest of spec, plan, tasks and contracts; `sdlc gate approved` passes only while those documents are unchanged since; `green-at-head` passes only for a clean, current, all-pass `verify` record on a still-clean tree; `evidence-for-ticks` needs a progress-log line with a real commit for every ticked task; `review --file <report>` checks a review report's shape: the first line is exactly `VERDICT: APPROVED` or `VERDICT: REJECTED`, the Scope's `Revision:` line names a commit in the repository (not necessarily `HEAD`), every finding row has Correction, Reason and Verify, a rejection has a finding and an approval has none, and the Findings section holds one table (`\|` is a literal pipe, cells of only dashes are empty, the template's example row is refused); in a workspace `--repo` reads the report and the revisions in that repo. It checks the shape, not whether the findings are right: a hex-looking word in the `Revision:` line is taken as a revision, and a real but unrelated commit passes. `scope --file <scope file>` compares the paths changed since the merge-base of the base branch (found as `sdlc budget` finds it, or `--base`), committed or not, untracked files included, with a Markdown scope file: the bullet items under a heading `Allowed paths` and, optionally, `Forbidden paths` are path patterns (the first backtick span of an item, or the whole item), so an issue body can be the scope file. `*` matches inside one path segment, `**` across segments, a pattern ending in `/` everything under that folder, anything else the exact path. A changed path fails when it is forbidden, or not allowed, or is the scope file itself; forbidden wins; a rename counts as both paths; nothing is allowed implicitly (list the spec folder, `.sdlc/` and lock files to change them); no allowed path at all is a failure. `<dir>` (or the `--repo` folder) must be the repository root, exit 2 otherwise, since changes outside a subfolder would not be seen; a setext heading (a paragraph underlined with `=` or `-`) counts as a heading, with the whole paragraph as its title. It checks paths, not content: an allowed file can still be changed wrongly, a shell edit is seen only once it is in the tree, and a scope file changed on the base branch itself is not seen. No hook, skill or CI template calls it yet. Exit 0 pass, 1 fail, 2 usage error. They report; hooks and CI (later stories) act on the exit code. |
| `sdlc verify <dir> [--repo <name>]` | Run the configured `commands` once each and write `.sdlc/evidence/verify.json` (revision, dirty flag, exit codes, no output). Exits 0 only if everything that ran passed. Last line: `verify: PASSED at <hash> (clean tree)` is the only verified-at-HEAD result. POSIX only; no lock if two runs overlap. `uninstall` keeps `.sdlc/evidence/` (the record is local state: add it to `.gitignore` if you don't want it committed). |
| `sdlc budget <dir> [--repo <name>] [--base <ref>] [--unit <id> --spec <NNN>]` | Read-only. Counts lines added plus deleted since the merge-base of the base branch (default: `origin/HEAD`, then `main`, then `master`), committed or not, untracked files included (a rename counts as a delete plus an add), without the spec folder, `.sdlc/` and `.claude/`, and compares them with `budget.target_lines` and `budget.reassess_lines`. With `--unit` and `--spec` it also compares the turns on that unit's `- usage` line in `tasks.md` with `budget.target_turns` and `budget.max_turns` (a running session's turns are not available). Last line `budget: OK`, `budget: ABOVE TARGET` (advice, exit 0) or `budget: REASSESS` (exit 1); exit 2 for a usage, config or git problem. |
| `sdlc discover <dir> [--json]` | Read-only inventory of the git repos in a workspace folder |
| `sdlc hook <bash|edit|stop>` | Internal: the enforcement hooks call it (see Enforcement below). Reads the host's JSON on stdin, always exits 0. |
| `sdlc lint` | Validate the kit itself |

### What lands in the project

| Path | Owner |
|---|---|
| `.claude/skills/sdlc*/` (or `.github/skills/` when the only target is Copilot; Copilot also reads `.claude/skills`) | kit |
| `.claude/agents/sdlc-*.md`, `.github/agents/sdlc-*.agent.md` | kit |
| `.sdlc/constitution.md`, `principles/`, `checklists/`, `templates/` | kit |
| The block between `<!-- BEGIN sdlc-kit -->` and `<!-- END sdlc-kit -->` in `AGENTS.md` and `.github/copilot-instructions.md` | kit |
| Everything outside those blocks; `.sdlc/config.json` | project |
| `specs/`, `docs/adr/`, glossary | project |

The checklists are loaded by trigger. Besides security, observability, performance, compatibility-migration, accessibility, requirements-quality and definition-of-done there are three more: `value-rules.md` (a check, transform or contract promise on a value that crosses a boundary), `ui-unmount-safety.md` (navigation, tabs, dialogs, remounts and conditional rendering) and `ui-evidence.md` (a change visible in a browser).

Never edit kit-owned files in place. Change the kit and run `update`, or put project rules in `.sdlc/config.json` → `extra_instructions`.

## Enforcement (opt-in)

By default the kit's rules are text the agent follows. Set `"enforce": true` in `.sdlc/config.json` (only the JSON `true` counts) and run `sdlc update`: for Claude Code the kit then writes three hook entries into `.claude/settings.json`, next to your own settings and hooks, which stay untouched.

| Hook | Refuses or warns |
|---|---|
| `Bash` | A `git push` or `gh pr create` unless `sdlc gate green-at-head` passes (a clean, current, all-pass `sdlc verify` record). |
| `Edit`, `Write`, `MultiEdit`, `NotebookEdit` | A source edit while the active spec (from the branch name, `NNN-`) is not approved or its documents changed since approval. Specs, docs, `.sdlc/`, `.claude/`, `.github/` and Markdown are not source. |
| `Stop` | Only warns: a ticked task without a progress-log line that holds a real commit. |

A refusal is a message the agent sees, never an exit code, so a broken hook cannot lock a session. A missing kit folder, an unreadable config or any error makes the hook allow and say so. `enforce` is read on every run: turn it off in the config and the hooks stop acting at once; `sdlc update` then removes the entries. `sdlc check` reports an edited or missing entry (`DRIFT`) and a moved kit (`KIT-PATH-MISSING`); `sdlc uninstall` removes exactly the kit's entries, keeps one you edited, and deletes a settings file the kit created once it is empty.

Things to know:

- Restart the Claude Code session after `install` or `update`; hooks are read at session start.
- `commands` must be set in `.sdlc/config.json`: with none, `sdlc verify` cannot pass and every push is refused.
- Run `sdlc verify` and the push as separate tool calls. A push chained after `verify` in one command is judged before `verify` runs.
- A refusal is the cue to run `sdlc verify` or to get the approval, not to work around it.
- GitHub Copilot has no hook equivalent: use CI (`sdlc check`, `sdlc verify`) there. Workspaces (`repos`) are not supported yet.

Known gaps (the hooks are a guard rail, not a sandbox):

- Shell edits (`sed -i`, `>`, `tee`, a script that writes files) are not seen by the edit hook.
- Pushes hidden in `$(...)` inside quotes, backticks, aliases, scripts, `eval` or `xargs` are not seen. A heredoc body that contains a push command is a false positive. A command the hook cannot tokenise (an unbalanced quote, such as an apostrophe in a trailing comment) is allowed with a note, `dash`, `ksh` and `fish` `-c` are not parsed, and wrapper options beyond the common ones (`env -C`, `sudo -D`) can hide a push.
- Each push is judged against this project's `verify` record, also when it targets another folder (`git -C ../other push`).
- An agent can still edit `.claude/settings.json`, `.sdlc/lock.json`, `.sdlc/config.json` or the evidence record (`.sdlc/evidence/verify.json`). `sdlc check` reports an edit to the kit's entries in the first; the others are caught only in review.

### Reviewer check commands

With `enforce` on, a project on Claude Code and at least one usable command under `commands` (`test`, `lint`, `typecheck`, `build` or `integration`), `sdlc update` renders `sdlc-reviewer` and `sdlc-security-reviewer` with `tools: Read, Grep, Glob, Bash`. The kit's bash hook then limits that shell: the reviewer may run a configured command string exactly, with nothing added (no chain, redirect, pipe or extra argument); the role is told to run it from the project root, but the hook does not check the folder, and the hook answers with an explicit allow so it runs without an approval prompt. Anything else either role runs is refused, and so is every command while `enforce` is off, in a workspace config, with the sandbox switched off, when the config cannot be read, when `.sdlc/lock.json` is missing, or when the hook's input cannot be read. The main session is unchanged.

- The configured commands are trusted not to write. Their code and the config come from the tree under review, so do not use this for untrusted branches: the same branch can change `commands`, the tests they run, `.claude/settings.json` and `.claude/agents/*.md`, and can also delete `.sdlc/lock.json`.
- The limit exists only while the kit folder, the hook entry and `enforce` are intact, and hooks are on. If the bash entry is missing or edited, or `disableAllHooks` is set in `.claude/settings.json` or `.claude/settings.local.json`, `sdlc update` renders the roles without `Bash` again, and `sdlc check` reports a role file that still lists `Bash` (`DRIFT .claude/agents/<role>.md: lists Bash and the bash hook entry is not intact`), also one the lock no longer records. `update` prints a `NOTE` for a hand-edited role file it leaves alone, and `uninstall` can leave such a file behind, still listing `Bash`: delete it.
- Hooks switched off anywhere else (your user settings in `~/.claude/settings.json`, managed settings) are not seen: the roles keep `Bash` and nothing limits it. Do not switch hooks off there while `enforce` is on.
- A missing kit folder, or a kit that cannot be imported, makes the hook only note it, for the reviewers too: the shell is then unlimited until the kit is back.
- A reviewer started by another sub-agent is not verified: the host may not report its role to the hook.
- A reviewer's run does not replace `sdlc verify`: the push gate still needs the evidence record.
- It needs `enforce` and Claude Code on POSIX (`sh`). GitHub Copilot is unchanged: its reviewers stay `['read', 'search']`.

### CI for any host

`adapters/ci/sdlc-gates.yml` is a GitHub Actions workflow that runs the same gates on every pull request: `sdlc check`, `sdlc verify`, `sdlc gate green-at-head`, and, for a branch named `NNN-…` with a spec folder, `sdlc gate approved` and `sdlc gate evidence-for-ticks`. It is the required-check route for GitHub Copilot, which has no hooks, and a second line behind the Claude Code hooks. It is not rendered by `install`: copy it to `.github/workflows/`, set the kit's `repository` and a pinned `ref` (a tag or commit, never a branch), and, if the kit repository is private, a read-only token as the secret `SDLC_KIT_TOKEN`. Then make the job `gates` a required check; branch protection is set by the repository owner, outside the kit.

- The workflow checks out the kit itself and calls it from there. The lock's `kit_path` names a path on a developer's machine, so `sdlc check` prints `KIT-PATH-MISSING` in CI; the workflow ignores that one line and fails on any other drift and on any error of `sdlc check`.
- `sdlc lint` is not a step: it validates the kit, so the kit's own CI runs it.
- A branch whose spec is still a draft fails the required check (`gate approved`), as the hooks refuse source edits then; approve the spec first. A pull request from a fork, or one opened by Dependabot, gets no repository secrets, so a private kit cannot be checked out for it: use a public kit repository, or exempt those pull requests from the required check.
- It cannot see an unapproved edit that never reaches a commit, or a shell edit; those stay with the hooks and with review.
- For another CI system, run the same commands in the same order.

Design and the pinned host format: `docs/contracts/hooks.md`, `docs/adr/0003-enforcement-model.md`.

## Multi-repo workspace

You can install the kit into a plain folder that holds several repos, for example `~/Projects/my-workspace`. The child repos are never written.

```bash
python3 ~/Projects/sdlc-kit/bin/sdlc install ~/Projects/my-workspace
```

To see the raw facts about every repo:

```bash
python3 ~/Projects/sdlc-kit/bin/sdlc discover ~/Projects/my-workspace
```

Then open Claude Code in the workspace folder and run `/sdlc-setup`. It detects the workspace and writes `.sdlc/workspace.md` (a map of the repos, their dependencies, commands, specs and agent surfaces) and `repos` in `.sdlc/config.json`, only after you approve. Next, run `/sdlc-context <repo>` to write a cited context file per repo (`.sdlc/context/<repo>.md`). `discover` marks it STALE once the repo moves on. From then on, `/sdlc` first names the repo each task belongs to and works inside it, under that repo's own `AGENTS.md`.

## Use it in plain language

After install and `/sdlc-setup`, you can just say what you want. You don't need to remember skill names. The skill descriptions and the rules in `AGENTS.md` let the agent pick the right one.

| You say | What happens |
|---|---|
| "Review this PR / my diff / this spec" | Loads `sdlc-review`, runs the checks, and starts the report with `VERDICT: APPROVED` or `VERDICT: REJECTED` (observed in one recorded run) |
| "GET /v1/products/x returns 500 instead of 404. Fix it." | Loads `sdlc-debug`: reproduce, find the root cause, write a failing test, then the smallest fix (started correctly in one run; the fix itself wasn't observed) |
| "We need a spec for X" / "Plan this feature" / "Break this plan into tasks" | Loads `sdlc-specify`, `sdlc-plan` or `sdlc-tasks` from their descriptions (not yet eval-tested in plain language) |
| "Pause here, I'll continue tomorrow" / "Pick up where we left off" | `sdlc-handoff` writes or reads a compact handoff (not yet eval-tested in plain language) |
| "What did we learn from this feature?" | `sdlc-retro` turns the corrections into proposed changes (not yet eval-tested in plain language) |

**For a bigger or unclear task, just describe it, or start with `/sdlc <task>`, in words like "/sdlc add sorting to the categories list".** The router skill is model-invocable (unreleased, after 0.6.0), so a non-trivial plain-language request should open it and a one-line typo should not; eval rows R6 and R7 checked that on 2026-11-04 with n = 3 on two models: a plain-language bug loaded `sdlc` first in 6/6 runs, a typo never did (6/6). `/sdlc` still works as before. It investigates, tells you which track (T0 to T4) it chose and why, and opens the steps as a todo list.

Tips:

- Say the outcome and the constraint, not the process: "fix the 500 on unknown product ids, keep the response shape" beats "run the debug skill".
- Approve at the stops. A T3 feature pauses for your approval before any code, and a review never edits.
- If the agent skips a step, name it: "use sdlc-review on this" or "grill me on this first".

## Use

Start with **`/sdlc <task>`**. It looks at the code, picks a track and opens the steps as a todo list.

| Track | When | Flow |
|---|---|---|
| T0 Trivial | No behaviour change | do → verify → offer ship |
| T1 Bug | Wrong behaviour | `sdlc-debug` → review → ship |
| T2 Change | One session, one seam, no contract, data or security change | grill (light) → mini-spec → `sdlc-tdd` → review → ship |
| T3 Feature | Contract, data model, security, more than one seam | specify → clarify → plan → tasks → analyze → **approval** → implement → converge → review → ship |
| T4 Initiative | Several features, teams or repos | grill → PRD → ADRs → T3 per feature |

Skills: `sdlc`, `sdlc-setup`, `sdlc-context`, `sdlc-grill`, `sdlc-specify`, `sdlc-clarify`, `sdlc-plan`, `sdlc-tasks`, `sdlc-analyze`, `sdlc-implement`, `sdlc-tdd`, `sdlc-debug`, `sdlc-review`, `sdlc-converge`, `sdlc-ship`, `sdlc-handoff`, `sdlc-retro`, `sdlc-usage`. The QA module adds `sdlc-qa-plan` and `sdlc-qa-automate`. A module may also ship a `rules.md`, rendered into the instructions under "Module rules" (`adapters/RENDERING.md`).

Roles (subagents): `sdlc-explorer`, `sdlc-planner`, `sdlc-implementer`, `sdlc-reviewer`, `sdlc-security-reviewer`. The model for each role is set in `adapters/models.json` and can be overridden per project in `config.json` → `models`. A reviewer on another model than the implementer reduces shared blind spots: the two do not miss the same things, and the reviewer does not just accept what it would have written. On Claude Code every model is from the same vendor, so the kit's defaults differ by tier (`sonnet` implements, `opus` reviews); on Copilot a model from another vendor is possible, and the kit sets none by default. A stronger reviewer costs more per review. When a project's settings make `sdlc-reviewer` or `sdlc-security-reviewer` resolve to the implementer's exact model for a target, `install`, `update` and `check` print `NOTE models: <target> <role> uses the implementer's model <model>; ...`; it is a note, never a failure, and two names for one model (an alias and its full id) are not detected.

## Usage metrics (opt-in)

Off by default. To record what a task, a bug or a fixed review finding cost, add this to `.sdlc/config.json`:

```json
{ "usage": { "enabled": true } }
```

Only the JSON value `true` turns it on. Then `sdlc-implement` (tasks and review findings) and `sdlc-debug` (bugs) run two commands around each unit, from the project root:

```bash
python3 .claude/skills/sdlc-usage/usage.py start <unit> --record <file> [--section <heading>]
python3 .claude/skills/sdlc-usage/usage.py stop  <unit> --record <file> [--section <heading>]
```

`start` writes a hidden mark with the time and the session id. `stop` reads the session transcript (and the sub-agent transcripts) and adds one line to the record that owns the unit: the feature's `tasks.md` Progress log for a task or a finding (`review1-F3`), and a `## Usage` section of the bug record for a bug.

```text
- usage T012: in 1,502 · cache-read 2,103,441 · cache-write 40,118 · out 18,004 · sub-agents 612,300 · 23 min wall · 41 turns · model claude-opus-5-5
```

- **Exact, not rounded.** Figures are the four token fields separately, sub-agents as one figure, wall time (clock time, including waiting for you), turns, and the models used. No cost.
- **`not available (<reason>)`, never 0.** If a transcript is missing or its shape is unexpected, the field says so and why. Copilot leaves no transcript, so it reports `not available (no transcript on this target)`.
- **Private and offline.** The script reads only ids, timestamps, model names and usage counters; it copies no message text, opens no network connection and starts no process.
- **Measured.** On recorded and live Claude Code runs the figures equal the CLI's own totals to the token, sub-agents included (`tests/fixtures/usage/real-run/`).
- **Limits.** The transcript format is documented by Claude Code as internal: re-run the UR1 check in `evals/scenarios.md` after a major version change. Wall time includes idle time. `claude --resume` keeps the session id, so one window spans the runs; a new session id adds a mark. Run one unit at a time: overlapping units are flagged `OVERLAP`. Fixes to `sdlc-analyze` findings are not measured.

Design: [contract](docs/contracts/usage.md), [ADR-0002](docs/adr/0002-usage-metric-technique.md).

## Develop the kit

```bash
python3 bin/sdlc lint
python3 -m unittest discover -s tests -t .
```

- Every skill follows the same sections: When to use, Inputs, Process, Rationalizations, Red flags, Verification, Principles applied. It stays at 200 lines or fewer; put detail in `references/`.
- Shared docs are referenced only as `.sdlc/...`. Lint fails on a path that doesn't exist.
- Bump `VERSION` for each release. `sdlc check` in a project reports `OUTDATED` when its lock is older.
- Each "must never happen" rule of ADR-0003 has an end-to-end test class in `tests/test_never.py`; adding a rule to the ADR's table without one fails the suite. Before a release, run `python3 -B tests/mutate_never.py`: it removes each enforcement mechanism in a temporary copy of the kit and exits 1 if `tests.test_never` stays green on any of them (a few minutes, longer on a busy machine; it never writes the kit; `python3 -B tests/mutate_never.py <words>` re-runs only the mutations whose label contains one of them).
- Lessons from projects arrive via `sdlc-retro` as proposals against this repo.
- `evals/` holds scenario prompts with expected behaviour. When you change a skill, run its prompt against a scratch repo with `python3 evals/run.py <prompt-file> <scratch-repo> --out <transcript.jsonl>` (see `evals/scenarios.md`).
