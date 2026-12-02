# Mini-spec: `sdlc gate review` validates a review record (E2.3)

Track: T2 · Status: implemented · Owner: phong.ngo.vn · Created: 2026-12-01

<!-- Roadmap story E2.3, wave 2; depends on E1.3 (`sdlc gate`, spec 005). The review report shape is `core/templates/review-report.md` (rendered to `.sdlc/templates/review-report.md`): the first line is exactly the verdict, a Scope list with a `Revision:` line, and a Findings table whose rows need Correction, Reason and Verify. The `sdlc-review` skill and both reviewer roles ask for that shape; nothing checks it, so a report that says "LGTM", names no revision or rejects without a correction passes as a review. -->

## Intent

A review is evidence only when it says what it decided, about which revision, and how each blocking finding would be closed. Today those rules are text in the template and the skill. This adds a fifth gate, `sdlc gate review`, that reads one review report and fails (exit 1) when the first line is not exactly `VERDICT: APPROVED` or `VERDICT: REJECTED`, the Scope names no revision that exists in the repository, or a finding row lacks a Correction, a Reason or a Verify. `sdlc-ship` runs it on the review report before any push, as it runs the other gates. The seam is `bin/sdlc_gate.py`, the `sdlc gate` argument parser, one line of `sdlc-ship`, and the README's gate list.

## Acceptance

- [x] `sdlc gate review <dir> --file <path>` reads the report at `<path>` (relative to `<dir>`, inside the project; a path outside it is an error, exit 2, as for the other gates) and prints one line per problem, then `gate review: PASS` or `gate review: FAIL (<n> problems)`, exit 0 or 1
- [x] Problems: the first line is not exactly `VERDICT: APPROVED` or `VERDICT: REJECTED` (no leading space, no other text, one verdict); no `Revision:` line in the `## Scope` section, or its value holds no commit hash (7 to 40 hex characters, either alone or as `<base>..<head>`, in backticks or not); a named hash that is not a commit in the repository (`git cat-file -e <hash>^{commit}`)
- [x] Findings: each data row of the table under `## Findings` (the header and separator rows and an all-empty row are not data) must have non-empty `Correction`, `Reason` and `Verify` cells, found by the header's column names, not by position; a missing column is one problem; `REJECTED` with no data row is a problem; `APPROVED` with a data row is a problem (a blocking finding under an approval; non-blocking ones go under Advisory)
- [x] `sdlc-ship` step 4 runs `python3 <kit_path>/bin/sdlc gate review . --file <the review report>` next to the other gates when the work had a review report, and a failing gate blocks the push; `sdlc lint` passes
- [x] README: the gate list names `review`, what it checks and what it does not (it reads the shape, not whether the findings are right)
- [x] Negative cases, by test: each problem alone; a pipe inside backticks in a cell does not split it; Windows line endings; a report with Advisory text but an empty Findings table passes as APPROVED; `--spec` given to `review` is an error; a missing file is an error (exit 2)

Verify: `python3 -B -m unittest tests.test_gate -v`, the full suite, and `python3 bin/sdlc lint`

## Decisions (2026-12-01, phong.ngo.vn accepted all four recommendations in chat; the track stays T2)

1. **How the gate finds the report.** Recommended: an explicit `--file <path>`. Reports live in a spec folder (`review.md`), next to a fix, or only in a PR; guessing the place would pass when no report is there. `review` takes no `--spec`.
2. **Which revision counts.** Recommended: a hash in the `Revision:` line that is a commit in this repository, not necessarily `HEAD`: a review is made before its fixes are committed, so requiring `HEAD` would fail every honest report. The gate does not check that the reviewed head is an ancestor of `HEAD`; stated as a limit.
3. **Rows under an approval.** Recommended: `APPROVED` with a blocking finding row fails, since the template says blocking findings make a rejection; the row checks (Correction, Reason, Verify) apply to every data row whatever the verdict.
4. **The kit's own review records.** Recommended: out of scope. `specs/*/review.md` in this repository are multi-pass logs with their own shape (a verdict line, then passes with advisory tables); they are not template reports and are not checked. The gate is for reports made from the template in a project.
