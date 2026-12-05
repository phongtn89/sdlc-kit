# Review: spec 014 invariants, boundary rules and state transitions in the plan

## Pass 1 on `ef30767` plus the working tree: VERDICT: APPROVED

The read-only `sdlc-reviewer` role (2026-12-06) traced all nine acceptance items to the files and found no blocking defect. It could not run commands. The implementer's checks at the same tree: the three new tests went RED first for the expected reason and then GREEN; three hand mutations (the section moved after `## Failure modes`, a table header shortened, `ST-` dropped from the analyze line) each turned a test red; `sdlc lint` ok; the full suite 723 OK. Cross-kit checks by the reviewer: no gate parses plan.md sections or `INV-`-style ids (the approval digest hashes plan.md whole; `evidence-for-ticks` reads only tasks.md); no `.sdlc/` reference was added; no other skill or role still says invariants or transitions live in `data-model.md`.

Advisory, not changed in this pass:

| Id | Advisory |
|---|---|
| A1 | `sdlc-plan` puts the new bullet under step 5, "only if the feature changes" contracts or data, which is narrower than the template's trigger ("crosses a component or service boundary"). A feature that calls an unchanged API of another service skips it, and `sdlc-analyze` then raises HIGH: a predictable round trip. |
| A2 | The spec's Intent says the section is always present, but the template's top comment, `sdlc-plan` step 4 ("keep each section only if it earns its place") and the section's own "Fill this when…" let a planner delete it on a single-module feature. |
| A3 | Test strategy has no ID column, so where an id goes in a row is unspecified. |
| A4 | Two analyze phrases can be read two ways: "whose test has no task" and "Seams list a contract or a second service". |
| A5 | The example rows `INV-1`, `BND-1`, `ST-1` left in place produce a Coverage HIGH; "unfilled template row" would be the truer finding. |
| A6 | The tests pin full header strings and exact phrases, as the Value gate test does; rewording a clause needs a test edit. One test requires exactly one plan-skill line naming the section. |
| A7 | Blank-line spacing around the new tests. |
| A8 | `sdlc-plan`'s Verification section does not check that every id is in Test strategy. |

Security (review stage): N/A because the change is template, skill text and content tests only, with no endpoint, stored field, credential, outbound call, dependency or CI step.

## After pass 1

A1 and A2 folded in on the owner's request (2026-12-06, in chat), test-first: the instruction moved from `sdlc-plan` step 5 into step 4's list of plan sections, with the template's trigger and "keep this section even when it holds only `N/A because <reason>` lines"; the template comment opens with "Keep this section in every plan". The two new assertions in `test_plan_skill_points_at_boundaries_and_state` and `test_plan_template_has_boundaries_and_state_tables` failed first (the plan line sat after step 5; the template lacked the keep line), then passed. The spec's acceptance item now names step 4. Not re-reviewed: the fold-in was proposed with a suite rerun and no second pass, and the owner chose it. After it: `sdlc lint` ok, the full suite 723 OK. A3 to A8 stay open.
