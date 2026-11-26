VERDICT: APPROVED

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
| A4 (advisory) | `ROLE_NAMED` missed a JSON-escaped role name in an oversized input. | Fixed test-first: `unreadable` also parses the input. The B1 test sends the name with each `-` escaped as `\u002d`. Mutation "an escaped role name in a large input is not parsed" added. |
| A5 (advisory) | `lists_bash` misses a role file with no `tools:` key, which inherits every tool. | Left: spec 009 territory (the role is rendered with a tools key and `ReviewerAbleToWrite` requires exactly one); noted for a follow-up. |
| A6 (advisory) | `strip()` instead of the four-character strip survived. | Fixed test-first: `\ftrue` and `true\v` are refused in `test_never`. |

After the fixes, at `0ae1799`: full suite 658 OK, lint ok, `mutate_never: 64 of 64 mutations caught by a failing test`.

Residual risks the reviewer listed (unchanged): everything rests on the host sending `agent_type`; a reviewer started by another sub-agent is not verified; configured commands come from the tree under review; hook timeouts and host-side hook errors were not probed. T014 is the live check.

## Pass 2 on `9d7311d`: VERDICT: APPROVED

A second fresh read-only agent (2026-11-26) reproduced each pass-1 fix in a scratch project through the rendered entry: B1, B2 (the local file as `true`, a directory, a dangling or outside symlink, unreadable), A1 (a read-only role file, an unwritable `.claude/`, first install, `uninstall`, a SKIPped entry), A2, A3, A4, A6 closed; A5 left as recorded. No blocking finding. 22 mutations of its own: 18 caught, 4 survived, none a write path.

| Id | Advisory | Outcome |
|---|---|---|
| 1 | `lists_bash` missed a quoted key, a space before the colon, a leading BOM and a comment line in a block list | Fixed test-first: four cases added to `RoleDrift`; hand mutations of the BOM and key handling each fail |
| 2 | An unreadable or directory local settings file treated as absent survived (M13, M14) | Pinned: `test_a_local_settings_file_that_cannot_be_read_counts_as_hooks_off`; the mutation fails |
| 3 | The sandbox flag refused only when exactly `True` survived (M20) | Pinned: the flag as `1` and `"yes"` is refused; the mutation fails |
| 4 | Any agent type ending in `reviewer` taken as a check role survived (M11) | Pinned: `sdlc-code-reviewer` and `reviewer` keep the main-session rules; the mutation fails |
| 5 | RENDERING.md's Bash condition omitted `disableAllHooks`, `repos` and the target | Fixed test-first: the line names them |
| 6 | A kit folder checked out to a version before spec 010 passes reviewer calls through and nothing compares versions | Left: residual; `check` reports `OUTDATED` only when the lock is older than the kit, never for an older kit (follow-up) |
| 7 | An unbounded stdin read could raise MemoryError, which only notes | Left: not realistic for host input |

After the fixes, at `afcb5f0`: full suite 659 OK, lint ok, `mutate_never: 64 of 64 mutations caught by a failing test`.
