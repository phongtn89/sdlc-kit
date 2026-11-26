# Review: spec 010 reviewer checks (E2.1)

## Pass 1 on `540b365`: VERDICT: REJECTED

A fresh read-only agent (2026-11-26) reviewed `e54b2d5..540b365`. It ran its own 20 mutations in scratch copies and piped host-ordered inputs through `sdlc hook bash`. The exact-string comparison held against every bypass it tried: chain, redirect, env prefix, inner newline, NBSP, VT, a list-typed command, an absent or unknown `agent_type`.

| Id | Finding | Outcome |
|---|---|---|
| B1 (medium) | `cmd_hook` read only `INPUT_CAP + 1` bytes. The host puts `agent_type` after `tool_input`, so a reviewer call with a command over 1 MiB was cut before its role. The hook then only noted it, and the host's own permission rules decided (fail open). | Fixed test-first: `cmd_hook` reads all of stdin. `test_input_too_large_with_the_role_after_the_command_is_refused` pipes host-ordered input through the rendered entry. Mutation "the hook input is cut at the cap" added. |
| B2 (medium) | The render verdict read only `.claude/settings.json`. Claude Code also takes `disableAllHooks` from `.claude/settings.local.json`, the user settings and managed settings, so the roles kept `Bash` while no hook ran. | Decided by phong.ngo.vn in chat: the project files only. Fixed test-first: `bash_entry_ok(text, cli, local)` is not ok when `.claude/settings.local.json` sets a truthy `disableAllHooks`, or is present but does not parse to an object. `update` renders no `Bash` and `check` reports the role DRIFT. User and managed settings are named as a residual in README and ADR, so every developer on a repository renders the same files. Mutation "hooks switched off locally are ignored" added. |
| A1 (advisory) | Settings were always written first. When the bash entry went, a failed role write left `Bash` with no entry. | Fixed test-first: the settings file goes first only while the entry stays; when it goes, the role files go first. Tests in `test_hooks` and `test_never` (a read-only role file). Mutation "the settings file always goes first" added. |
| A2 (advisory) | The README claimed the hook checks the project root, and refuses an unreadable lock. | Fixed: the README says the folder is role guidance, not checked, and that the lock is refused when missing. |
| A3 (advisory) | The ADR addendum said the hook refuses on any error. A missing kit folder or a kit that cannot be imported only notes. | Fixed: the ADR and README say so. |
| A4 (advisory) | `ROLE_NAMED` missed a JSON-escaped role name in an oversized input. | Fixed test-first: `unreadable` also parses the input. The B1 test sends `sdlc-reviewer`. Mutation "an escaped role name in a large input is not parsed" added. |
| A5 (advisory) | `lists_bash` misses a role file with no `tools:` key, which inherits every tool. | Left: spec 009 territory (the role is rendered with a tools key and `ReviewerAbleToWrite` requires exactly one); noted for a follow-up. |
| A6 (advisory) | `strip()` instead of the four-character strip survived. | Fixed test-first: `\ftrue` and `true\v` are refused in `test_never`. |

After the fixes, at `0ae1799`: full suite 658 OK, lint ok, `mutate_never: 64 of 64 mutations caught by a failing test`.

Residual risks the reviewer listed (unchanged): everything rests on the host sending `agent_type`; a reviewer started by another sub-agent is not verified; configured commands come from the tree under review; hook timeouts and host-side hook errors were not probed. T014 is the live check.
