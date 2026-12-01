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
