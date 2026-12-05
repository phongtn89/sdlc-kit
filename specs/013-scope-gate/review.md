# Review: spec 013 sdlc gate scope

All passes were on `e4f6b59` plus the uncommitted working tree of `feat/013-scope-gate`, so no pass names a head commit. The reviewer was the read-only `sdlc-reviewer` role (2026-12-06); it cannot run commands, so every finding was a hand trace, and the implementer ran the checks.

## Pass 1: VERDICT: REJECTED

Checks before the pass: `tests.test_gate.ScopeGate` 15 OK, the full suite 716 OK, lint ok. Eight hand mutations of the gate (forbidden ignored, scope-file check removed, an empty allowed list passing, `*` crossing a segment, untracked files not listed, renames collapsed, fences read, `..` accepted) each turned the class red.

| Id | Finding | Outcome |
|---|---|---|
| F1 (P2) | A scope file, or its folder, swapped for a symlink to an ignored file was not reported as changed: the check compared only the resolved path, which git never lists. The new, wider scope was read and the gate passed. | Fixed test-first: the changed paths are compared with the path as given and with the resolved one. `test_review1_f1_a_scope_file_swapped_for_a_symlink_is_a_change`. |
| F2 (P2) | With `<dir>` a subfolder of a repository, changes outside it were never listed, so the gate passed. | Fixed test-first: a folder that is not the repository root is exit 2. `test_review1_f2_a_folder_inside_a_repository_is_refused`. |
| F3 (P2) | A setext heading (`Forbidden paths` underlined with `---`) was not a heading, so its items were read as allowed. | Fixed test-first: an underlined text line is a heading. `test_review1_f3_setext_headings_are_headings`. The fix was too wide: see F4. |

Advisory, not changed: a forbidden pattern that can never match (an item without backticks and with trailing words, a folder without its `/`, a heading in another case) is silently nothing; a wildcard in a folder pattern (`src/*/`) is literal; a submodule bump is listed without a trailing `/`; `--file` in another letter case on a case-insensitive file system misses the self-change check; an indented code block under a heading is read as items; `--assume-unchanged` and `--skip-worktree` hide working-tree edits; a file name that is not UTF-8 is exit 2, not 1; the `--file` misuse message now reads "only for review and scope".

## Pass 2: VERDICT: REJECTED

Checks before the pass: `ScopeGate` 18 OK, the full suite 719 OK, lint ok. F1, F2 and F3 were confirmed closed.

| Id | Finding | Outcome |
|---|---|---|
| F4 (P2) | A regression from the F3 fix: any text line followed by `---` ended the section, also an item's continuation line, a blockquote or indented code, where the `---` is a thematic break; the forbidden items after it were dropped. And only the last line of a multi-line paragraph was taken as the title, so a paragraph ending in `Allowed paths` opened an allowed list. | Fixed test-first: an underline makes a heading only under a paragraph, and the title is the whole paragraph. `test_review2_f4_an_underline_is_a_heading_only_after_a_whole_paragraph`. |

Advisory, not changed: a workspace `--repo` folder inside a larger repository is refused (exit 2), which the spec does not say; a failed or timed-out `rev-parse --show-prefix` is ignored; a `- - -` thematic break is read as an item with the literal pattern `- -`.

## After pass 2

`ScopeGate` 19 OK, the full suite 720 OK, lint ok. The F4 fix has **not** been re-reviewed: the owner (phong.ngo.vn) accepted the change as it is on 2026-12-06, in chat, without a third pass and so without an approving one. No `sdlc gate review` was run on this record: it is a multi-pass log, not a template report (spec 012, decision 4).

Security (implementation stage): PASS for the kit's own safety, by the reviewer in pass 1: the gate is read-only, runs only fixed git argument lists, checks `--base` with `rev-parse --verify` and refuses one that starts with `-`, opens no network connection, and confines `--file` with `safe_path`. F1 to F4 were gaps in the control's strength, each of them a change passing that should fail.
