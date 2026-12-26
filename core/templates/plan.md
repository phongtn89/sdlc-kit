# Plan: [Feature name]

Spec: [spec.md](spec.md) · Status: draft · Created: [YYYY-MM-DD]

<!-- HOW the approved spec will be built. Every section must change a decision or a test; delete anything that only restates the spec. -->

## Summary

<!-- 2–4 sentences: the chosen approach and the riskiest part. -->

## Technical context

<!-- Facts that constrain the design. Write NEEDS CLARIFICATION rather than guess. -->

- Language / runtime:
- Key dependencies:
- Storage:
- Testing:
- Target (service, app, package):
- Constraints (performance, compliance, platform):

## Constitution check

<!-- One row per principle that this plan touches. "justify" rows must appear under Complexity justifications. -->

| Principle | Pass / justify | Note |
|---|---|---|
| subtract-before-adding | | |
| thin-vertical-slices | | |
| prove-it-works | | |

## Seams & blast radius

<!-- Where the change lands and who is affected. Read the callers; do not guess. -->

- Seams (path:symbol):
- Callers / consumers affected:
- Contracts touched (API, event, SDK, schema):
- Migrations:

## Approach & alternatives considered

| Option | Pros | Cons | Decision |
|---|---|---|---|
| A | | | chosen |
| B | | | rejected because |

## Data model / contracts (optional — delete if N/A)

<!-- Point to data-model.md and contracts/ instead of inlining them. -->

- [data-model.md](data-model.md)
- [contracts/](contracts/)

## Boundaries & state

<!-- Keep this section in every plan, even when it holds only `N/A because <reason>` lines. Fill it when the feature crosses a component or service boundary, owns a stateful entity, or changes either. Keep all three tables; replace a table that does not apply with one line, `N/A because <reason>`. Each row has an id, and every id must appear in the Test strategy table below, so each rule is traceable to a test. Entity shapes and ownership stay in data-model.md. -->

### Invariants

| ID | Invariant (always true) | Enforced by | Test |
|---|---|---|---|
| INV-1 | | | |

### Boundary rules

<!-- Allowed routes next to the forbidden ones. A forbidden row names its source: an ADR, a spec or a contract. -->

| ID | From | To | Allowed or forbidden | Via (contract) | Source |
|---|---|---|---|---|---|
| BND-1 | | | | | |

### State transitions

| ID | Entity | From | Event | Guard | To | On failure or retry | Idempotency key |
|---|---|---|---|---|---|---|---|
| ST-1 | | | | | | | |

## Failure modes

<!-- Only the ones that can occur. For each: what happens and how the design handles it. -->

| Failure | Handling |
|---|---|
| Timeout / dependency down | |
| Retry / duplicate request (idempotency) | |
| Concurrent update | |
| Partial failure mid-operation | |
| Rollback of a bad release | |

## Security & observability

<!-- Load .sdlc/checklists/security.md and .sdlc/checklists/observability.md (plus performance, compatibility-migration, accessibility, value-rules, ui-unmount-safety, ui-evidence where relevant). List only the items that need design decisions. -->

- Checklists loaded:
- Decisions:
- Security: PASS (evidence) | FAIL (finding) | N/A because <reason>

<!-- Replace the Security line with one of its three forms. A missing line counts as FAIL. An open P0, P1 or P2 finding blocks the next stage. Only a named person accepts a risk, never an agent. -->

## Test strategy

<!-- Agree the seam for each test before writing it. RED commands must fail before implementation. -->

| Behaviour | Test seam | Level | RED command |
|---|---|---|---|
| | | unit / integration / e2e | |

## Rollout & rollback

- Rollout order / flags:
- Rollback steps:
- Value gate (only when an SC is a measured threshold; else delete): the cheapest measurement that can run before implementing (for example a baseline run and the mix of task types), the kill threshold, and its result.

## Complexity justifications (only if a principle is violated)

| Principle | Why it is violated | Simpler option rejected because |
|---|---|---|
