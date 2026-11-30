VERDICT: APPROVED

# Review: spec 011 the reviewer's model (E2.2)

## Pass 1 on `9741b74`: VERDICT: APPROVED

A fresh read-only agent (2026-11-30) reviewed `main..9741b74` in a scratch copy: `tests.test_sdlc` 131 OK, full suite 666 OK, lint ok. It mapped each acceptance line to code and a failing test, and ran these by hand, all as the spec claims:
- the update SKIP path: exit 2 kept;
- check with other drift: exit 1 kept;
- a clean check: the note only, exit 0, no `ok` line, as with `NOTE KIT-PATH-MISSING`;
- an empty reviewer falling back to the implementer's model, where the note agrees with the rendered `model:`;
- odd configs: `null`, whitespace-only strings, a trailing space, both targets.

Ten mutations of its own: 8 caught, 2 survived.

| Id | Advisory | Outcome |
|---|---|---|
| 1 | The "empty falls back" subcase could not tell fallback from ignoring the empty value (mutant `mine.get(role, kits.get(role))` survived) | Fixed test-first: `test_an_empty_reviewer_falls_back_to_its_default_and_is_compared`; the mutant fails |
| 2 | The whitespace guard was untested (the strip mutant survived) | Fixed: a whitespace-only subcase; the mutant fails |
| 3 | No test of the note on the update SKIP path or on check with other drift | Fixed: `test_the_note_keeps_the_exit_codes_of_a_skip_and_of_drift` |
| 4 | `"models": null` crashes `render_role` on install (pre-existing, `bin/sdlc` `render_role`) | Left: not from this diff; follow-up |
| 5 | `models.claude` as a truthy non-object crashes `render_role` on install (pre-existing) | Left: same follow-up |

Residual risks: aliases and whitespace variants of one model are not detected (decision 2, stated in the README); a lock whose `targets` is a string gives no note, no crash.
