# Review: spec 012 sdlc gate review (E2.3)

## Pass 1 on `edb4c95`: VERDICT: REJECTED

A fresh read-only agent (2026-12-01) reviewed `main..edb4c95` in a scratch copy: `tests.test_gate` 72 OK, lint ok. Exit codes 0, 1 and 2 behaved as specified. The README row and the ship step matched the code, apart from `--repo`. 19 mutations of its own: 14 caught, 5 survived.

| Id | Finding | Outcome |
|---|---|---|
| F1 (P2) | An escaped `\|` outside backticks split a cell. Every later cell moved right, so a row with an empty Verify passed (exit 0). | Fixed test-first: `cells` reads `\|` as a literal pipe. `test_an_escaped_pipe_does_not_split_a_cell`. |
| A1 | One git process per hash, uncapped. A 2 MiB Revision line ran for minutes. | Fixed test-first: at most 4 revisions, checked with one `cat-file --batch-check`. |
| A2 | Only an exact `## Findings` heading counted. A missing section passed an approval. | Fixed test-first: the heading is matched case-insensitively and may carry text after `Findings`. A missing `## Findings` section is a problem; a `###` heading counts as missing. |
| A3 | Rows after a blank or text line, a second table, dash-only cells and the template's example row passed. | Fixed test-first: a second table is a problem, cells of only dashes are empty, and the example row is refused. |
| A4 | A BOM, an uppercase hash, a bold label or header, and an unbalanced backtick failed. | Fixed test-first: each is read. A hex-looking word in the Revision line is still taken as a revision; stated in the README. |
| A5 | `--repo` was not documented, and no repository gave a misleading message. | Fixed: README and `sdlc-ship` name `--repo`. A folder without a commit gives "no git repository with a commit here". Both are tested. |
| A6 | No tests for `--repo`, no repository, the end of a table, or hash boundaries. | Fixed with the tests above. |

At `09b65b0`, I ran 19 hand mutations of the rewritten parser: 18 were caught. The one survivor, any object type accepted in the batch answer, is equivalent: `^{commit}` makes git report anything that is not a commit as missing. The full suite and lint pass.

## Pass 2 on `09b65b0`: VERDICT: REJECTED

A second fresh read-only agent (2026-12-01) reproduced every pass-1 item as closed: `tests.test_gate` 80 OK, full suite 690 OK, lint ok. It ran 14 mutations of its own: 10 caught, 4 survived (2 equivalent).

| Id | Finding | Outcome |
|---|---|---|
| F1 (P2) | An escaped backtick, or a lone one, together with a pipe inside a code span gave a row more cells than the header. The real empty Verify fell past the last column, so the report passed (exit 0). | Fixed test-first: `\`` is a literal backtick, and a row with more cells than its header is a problem (`finding F1 has more cells than the header`), the net for any wrong split. Tests: `test_an_escaped_or_lone_backtick_cannot_shift_the_columns`, `test_a_row_longer_than_the_header_is_a_problem`. |
| 1 | A placeholder row of only dashes under APPROVED failed. | Fixed test-first: a row whose cells are all empty or dashes is not data. |
| 2 | `**Revision**:` (colon outside the bold) was not read. | Fixed test-first. |
| 3 | A table without leading pipes is not read. | Left: not the template's shape. |
| 4 | A full 64-hex hash is not a revision. | Left: the spec says 7 to 40 characters. |
| 5 | A hex-looking branch name or a tag passes as a revision. | Left: `^{commit}` resolves refs and peels tags; within decision 2. |
| 6 | A `VERDICT:` line inside a code fence counted as a second verdict. | Fixed test-first: fenced lines are skipped. |
| 7 | An ambiguous short hash fails, but with the "not a commit" message. | Left: it fails safely; no collision could be built for a test. |
| survivors | A table without a separator row would drop its first row; any answer containing "missing" would be accepted. | The first is pinned by `test_a_table_without_a_separator_keeps_its_first_row`. The second stays a gap: there is no test for an ambiguous answer. |

At `588e164`, 27 hand mutations of the parser: 26 caught. The survivor, any object type accepted, is equivalent. Full suite and lint pass.

## Pass 3 on `df822b4`: VERDICT: REJECTED

A third fresh read-only agent (2026-12-01) confirmed the pass-2 F1 closed and found no normal template report that exits 1. It ran 14 mutations of its own: 7 caught, 3 equivalent, 4 real gaps.

| Id | Finding | Outcome |
|---|---|---|
| F1 (P2) | Headings and tables inside a code fence or an HTML comment were read. A fenced `## Advisory` under Findings moved the real table out, and a fenced `## Findings (example)` hid the real section; both exited 0. | Fixed test-first: `visible()` blanks fenced blocks and comments line for line before sections, tables and the second-verdict check read the report. A fence closes on its own character, at least as long. |
| F2 (P2) | A data row without a leading pipe ended the table for the gate, but GFM keeps it as a row. | Fixed test-first: once a table has its header and separator, any non-blank line holding a pipe is a row. |
| advisory | GFM splits a pipe inside backticks; the gate, by the spec's rule, does not. | Left: the spec's rule. The longer-row check still refuses a row that would shift. |
| advisory | The code comment said GFM never makes a row longer than its header. | Fixed: GFM drops the extra cells, and the gate refuses the row. |
| advisory | With two columns of one name, only the first is checked. | Left: not the template's shape. |
| gaps | No tests for `~~~` or indented fences, a fence that closes, a row ending in `\|`, or content after a closed comment. | Tests added, including the template's comment before the table. |

At `63f3a5a`, 10 hand mutations of the new code: 9 caught. The survivor, stripping a trailing escaped pipe, is equivalent: only the cell text changes. A report made from the real template behaves as intended: a filled rejection passes, an approval that keeps a finding fails, and the bare template fails three ways. Full suite and lint pass.

## Owner decision (2026-12-02)

phong.ngo.vn accepted the change after pass 3 and approved the merge in chat, with its pass-3 findings fixed and no fourth pass. No review pass ended APPROVED: each of the three found a new P2 Markdown edge case in the hand-written table parser that let a malformed report pass, and each was fixed test-first. The reports the gate reads come from the kit's own reviewer agents, so these are robustness gaps, not attacks. Further parser cases are follow-ups.
