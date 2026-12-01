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
