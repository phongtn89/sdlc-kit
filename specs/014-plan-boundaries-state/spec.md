# Mini-spec: invariants, boundary rules and state transitions in the plan

Track: T2 · Status: implemented <!-- draft | approved --> · Owner: phong.ngo.vn · Created: 2026-12-06

<!-- Not a roadmap story yet: step 3 of the 2026-12-06 audit against the "upgrade pillars" proposal (Pillar A, executable architecture specs). The fleet's Technical Concept template (jtl-platform-shop-standards, `templates/confluence/technical-concept.md`, version 2, owned by its spec 021) already holds invariants, interfaces, failure modes and idempotency, but as prose; the owner chose to add the fixed tables to the kit's own plan template instead (2026-12-06, in chat), knowing that in the pilot workspace only repos on the kit's process use it. Today `sdlc-plan` step 5 asks for "invariants, state transitions" in `data-model.md`, which is optional and has no template, and `sdlc-analyze` checks neither. The pattern is the Value gate (spec 001 lesson L3): a template field, one analyze check and a content test. -->

## Intent

A reviewer, human or agent, can only check a design rule that is written as a row: "Storefront never calls the payment service" in a paragraph is easy to agree with and impossible to trace to a test. This adds a section to the plan template with three small tables (invariants, boundary rules between components, state transitions), each row with an id, and makes `sdlc-analyze` report a row that no test covers. The tables are always present; a feature that has none of these writes `N/A because <reason>`. The seam is `core/templates/plan.md`, step 4 of `core/skills/sdlc-plan/SKILL.md`, the Coverage and Feasibility passes of `core/skills/sdlc-analyze/SKILL.md`, and `tests/test_sdlc.py`.

## Acceptance

- [x] `core/templates/plan.md` has a section `## Boundaries & state`, after `## Data model / contracts` and before `## Failure modes`, with three tables:
  - **Invariants**: `| ID | Invariant (always true) | Enforced by | Test |`, ids `INV-1…`
  - **Boundary rules**: `| ID | From | To | Allowed or forbidden | Via (contract) | Source |`, ids `BND-1…`; a forbidden row names its source (an ADR, a spec, a contract)
  - **State transitions**: `| ID | Entity | From | Event | Guard | To | On failure or retry | Idempotency key |`, ids `ST-1…`
- [x] The section's comment says when it applies (the feature crosses a component or service boundary, owns a stateful entity, or changes either), that a table that does not apply is replaced by `N/A because <reason>`, and that every row id must appear in the Test strategy table
- [x] `sdlc-plan` step 4 (filling plan.md, not step 5, which applies only when contracts or data change) points at that section for invariants, boundary rules and state transitions and says to keep it even with only `N/A` lines; `data-model.md` keeps entity shapes and ownership, so the two do not repeat each other (amended after review pass 1, A1 and A2)
- [x] `sdlc-analyze` Coverage pass: an `INV-`, `BND-` or `ST-` id from plan.md that appears in no Test strategy row, or whose test has no task, is HIGH
- [x] `sdlc-analyze` Feasibility pass: the section missing, or a table missing with no `N/A because` line, while the plan's Seams list a contract or a second service, is HIGH
- [x] A content test in `tests/test_sdlc.py`, like `test_value_gate_in_plan_template_and_analyze`: after install, the rendered plan template has the section between its two neighbours and the three table headers; the rendered `sdlc-analyze` names `INV-`, `BND-` and `ST-` in one Coverage line; the rendered `sdlc-plan` names the section
- [x] Negative case, by test: the test fails when the section is moved after `## Failure modes` or one header is dropped (checked by hand once, not kept as a test)
- [x] Both skills stay at 200 lines or fewer; `sdlc lint` passes; the full suite passes
- [x] No behaviour change to the gates, the hooks, `sdlc-tasks` or the spec template

Verify: `python3 -B -m unittest tests.test_sdlc -v`, the full suite, and `python3 bin/sdlc lint`

Security (design stage): N/A because the change is template and skill text only; it adds no endpoint, stored field, credential, outbound call, dependency or CI step.

## Decisions (2026-12-06, phong.ngo.vn accepted all five recommendations in chat; the track stays T2)

1. **Where the tables live.** Recommended: in `plan.md`, always present, with `N/A because <reason>` for a table that does not apply. `data-model.md` is optional and a deleted section cannot be checked. Alternative: a `data-model.md` template; rejected because most features never write that file.
2. **Which tables.** Recommended: the three above. Acceptance scenarios stay in `spec.md`, which already uses Given/When/Then; types and schemas stay in `contracts/`. A table for "allowed" paths is kept in Boundary rules beside the forbidden ones, so a reader sees the intended route next to the banned one.
3. **Severity.** Recommended: HIGH, not CRITICAL. CRITICAL is kept for a constitution violation, missing P1 coverage or a blocking contradiction; an untested invariant is a likely defect, which is what HIGH means in the skill.
4. **No mechanical check yet.** Recommended: the check is a step in `sdlc-analyze` (ladder level 0 and 1), as the Value gate is. A gate that parses the tables can follow once real plans use them; spec 012's three review passes on a Markdown table parser are the cost to weigh first.
5. **No live eval run.** Recommended: the content test pins the text, as for the Value gate. The README asks for an eval run when a skill changes; this change adds one check line to an existing pass and does not change when either skill triggers, so the trigger evals are unaffected. Stated as a gap.
