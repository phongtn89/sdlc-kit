# Mini-spec: the reviewer's model differs from the implementer's by configuration (E2.2)

Track: T2 · Status: implemented · Owner: phong.ngo.vn · Created: 2026-11-30

<!-- Roadmap story E2.2, wave 2. Roles take their model from `adapters/models.json`, overridable per project in `.sdlc/config.json` → `models.<target>.<role>` (`bin/sdlc` `render_role`). Today the Claude defaults already differ (implementer `sonnet`, reviewer and security reviewer `opus`), Copilot has no defaults, and nothing tells a project that sets the reviewer to the implementer's model that the review has lost its independence. -->

## Intent

An independent review is weaker when the reviewer runs on the same model as the implementer: the two share blind spots, and the reviewer tends to accept what it would have written. The kit keeps distinct defaults for Claude Code but says nothing when a project override makes them equal, and nothing for Copilot, where models from different vendors are available. This adds a note, never a failure, when a project's resolved model for a reviewing role equals the implementer's for the same target, and documents the trade-off. Nothing changes when `models` is unset. The seam is `bin/sdlc` (`install`, `update`, `check`) and the README.

## Acceptance

- [x] For each target, the resolved model of `reviewer` and of `security-reviewer` (the project's `models.<target>.<role>`, else `adapters/models.json`) is compared with the implementer's; when both are set and equal (exact string), `install`, `update` and `check` print `NOTE models: <target> <role> uses the implementer's model <model>; set models.<target>.<role> in .sdlc/config.json to another model for an independent review`, one line per role and target
- [x] The note changes no exit code and no rendered file; `check` stays `ok`-equivalent apart from the note line (exit 0 when nothing else drifts)
- [x] No note when either model is unset for that target (the host's default is unknown to the kit), so a default install for Claude and Copilot prints nothing new
- [x] Negative cases, by test: different models, the implementer unset, a reviewer override equal to the implementer's default, an implementer override equal to the reviewer's default, a target not installed, an empty value (it falls back to the kit's default, as `render_role` does), a value that is not a string (never compared)
- [x] README: the roles paragraph states the trade-off (an independent model reduces shared blind spots; on Claude Code every choice is the same vendor, so the kit's defaults differ by tier; on Copilot a model from another vendor is possible; a stronger reviewer costs more) and names the note
- [x] `sdlc lint` passes; the full suite is green

Verify: `python3 -B -m unittest tests.test_sdlc -v`, the full suite, and `python3 bin/sdlc lint`

Red first: six of the seven new `ModelNotes` tests failed before the change (the seventh, a `models` value that is not an object, held already). Ten hand mutations of `model_notes` each fail `tests.test_sdlc` (no note in sync or in check, an unset implementer compared, the security reviewer left out, no fallback to defaults, the project ignored, non-strings compared, every target instead of the installed ones, the note turned into drift, the project's type unchecked); the review's two survivors were closed with tests (`review.md`).

## Decisions (2026-11-30, phong.ngo.vn accepted all four recommendations in chat; the track stays T2)

1. **Where the warning lives.** Recommended: a `NOTE` from `install`, `update` and `check`, which read the project's config. `sdlc lint` validates the kit, not a project, so it cannot see an override; a failure would block a deliberate choice (one model for cost, or a host that offers only one).
2. **What counts as the same model.** Recommended: the exact resolved string. A "family" rule has nothing to work with on Claude Code (every model is Claude, so it would always fire) and would need a vendor table for Copilot that goes stale. Aliases of one model (`opus` and its full id) are not detected; stated as a limit.
3. **New defaults.** Recommended: none. The Claude defaults already differ (`sonnet` and `opus`); Copilot model names depend on the plan and change often, so a default there would break installs; the note covers a project that sets them.
4. **Which roles.** Recommended: `reviewer` and `security-reviewer` against `implementer`, the pair the review checks. `planner` and `explorer` are out: they do not judge the implementer's work.
