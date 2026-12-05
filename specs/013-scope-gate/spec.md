# Mini-spec: `sdlc gate scope` checks a change against its allowed paths

Track: T2 · Status: implemented <!-- draft | approved --> · Owner: phong.ngo.vn · Created: 2026-12-06

<!-- Not a roadmap story yet: it comes from the 2026-12-06 audit of the kit against the "upgrade pillars" proposal (Pillar B, scope lock). The issue packet itself is out of scope: the pilot fleet already has it (`create-implementation-issue`, its template, a triage verdict, a readiness script and a PR size guardrail), so a second packet format in the kit would be a copy. What nothing checks today, in the kit or in the fleet, is which paths a change may touch: `sdlc budget` and the fleet's guardrail count lines and files, and the task line's `files:` field is prose. A small change can still edit a shared contract or add a dependency. Builds on spec 005 (`sdlc gate`) and reuses spec 008's way of finding the changed paths. -->

## Intent

A human who approves an issue or a task list approves a scope, but the scope is only words: nothing fails when an agent changes a file outside it. This adds a sixth gate, `sdlc gate scope`, that reads a scope file (a list of allowed path patterns and, optionally, forbidden ones), lists the paths changed since the merge-base of the base branch, and fails (exit 1) when a changed path is forbidden or is not allowed. It reads and reports; it runs nothing and writes nothing. The seam is `bin/sdlc_gate.py`, the `sdlc gate` argument parser and the README's gate list.

## Acceptance

- [x] `sdlc gate scope <dir> --file <path> [--base <ref>] [--repo <name>]` reads the scope file at `<path>` (relative to `<dir>`, inside the project; a path outside it is exit 2, as for `gate review`), prints one line per problem, then `gate scope: PASS` or `gate scope: FAIL (<n> problems)`, exit 0 or 1
- [x] The scope file is Markdown. The bullet items under a heading whose text is exactly `Allowed paths` are the allowed patterns; those under `Forbidden paths` are the forbidden ones (any heading level; an item's pattern is its first backtick span, or the whole item when it has none). Other content is ignored, so an issue body can be the scope file
- [x] A changed path is a problem when it matches a forbidden pattern (`<path>: forbidden by <pattern>`) or matches no allowed pattern (`<path>: not in the allowed paths`). Forbidden wins over allowed. One line per path
- [x] Patterns are relative to the repository root, `/`-separated: `*` matches inside one path segment, `**` matches across segments, a pattern ending in `/` matches everything under that folder, anything else matches the exact path. Matching is case-sensitive. A pattern that is absolute, contains `..` or is empty is exit 2
- [x] Changed paths are those that differ between the merge-base of the base branch and the working tree, committed or not, untracked files included (ignored files are not); a rename counts as both its old and its new path; a deleted file counts. The base is found as `sdlc budget` finds it (`origin/HEAD`, then `main`, then `master`, or `--base`)
- [x] Nothing is allowed implicitly: the spec folder, `.sdlc/`, `.claude/` and lock files must be listed to be changed
- [x] The scope file itself: when it is a tracked or untracked file of the repository and is among the changed paths, that is a problem (`<path>: the scope file changed`), whatever the patterns say
- [x] No `Allowed paths` heading, or one with no item, is a problem (`no allowed paths`), not a pass. `Forbidden paths` is optional. With no changed path the gate passes
- [x] `--spec` and `--by` given to `scope` are exit 2; a missing or unreadable scope file is exit 2; a git failure or timeout is exit 1 with the reason, as for the other gates
- [x] Negative cases, by test: each problem alone; a path allowed and forbidden at once; `*` not crossing a `/`; `**` crossing it; a folder pattern; a rename out of the allowed paths; an untracked file outside them; a pattern only in a fenced code block is not a pattern; Windows line endings; a repository with no commit
- [x] README: the gate list names `scope`, what it checks and what it does not (paths, not content: an allowed file can still be changed wrongly, and a shell edit is seen only once it is in the tree)
- [x] No behaviour change to the other gates, to the hooks or to `adapters/ci/sdlc-gates.yml`; `sdlc lint` passes

Verify: `python3 -B -m unittest tests.test_gate -v`, the full suite, and `python3 bin/sdlc lint`

Security (design stage): PASS. The gate is read-only, runs no command taken from the scope file or the config, opens no network connection, and confines `--file` to the project as the other gates do. To be re-checked at implementation.

## Decisions (2026-12-06, phong.ngo.vn accepted all five recommendations in chat; the track stays T2)

1. **How the gate finds the scope.** Recommended: an explicit `--file <path>`, as `gate review` does. The scope may live in an issue draft, a spec folder or a file CI writes from the issue body; guessing the place would pass when no scope is there. Alternative: read the `files:` fields of `tasks.md` with `--spec`; rejected for now because those fields are free prose in existing task lists.
2. **The file's shape.** Recommended: two Markdown headings with bullet lists, so the issue body is the scope file and no second document has to be kept in step. Alternative: a JSON file; exact, but a second artifact that can drift from the issue.
3. **Nothing implicit.** Recommended: the spec folder, `.sdlc/` and lock files are not allowed unless listed. `sdlc budget` leaves them out of its count because they are not source; here leaving them out would let a change to `.sdlc/config.json` (the commands `verify` runs) pass unseen.
4. **The scope file is not self-editable.** Recommended: a change to the scope file inside the measured range always fails. It does not stop an agent that edits the file and commits to the base branch; that stays with review and branch protection. Stated as a limit.
5. **Not wired in yet.** Recommended: this change adds the gate only. Calling it from `sdlc-ship`, the hooks or the CI template is a follow-up, once a project has used the file shape on real issues.
