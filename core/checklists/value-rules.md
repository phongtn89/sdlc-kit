# Value rules

Load for any change that adds or changes a rule about a value that crosses a boundary: a check (allowed characters, a length limit, a safe target), a transform (cut, trim, default, prefix) or a contract promise ("shown unchanged").

## In the requirement
- [ ] The scope of every check is named: the whole value or one part of it (path, query, fragment, segment).
- [ ] Where a check covers only part of the value, the requirement says what is allowed outside that part, with one example.
- [ ] Where two requirements touch the same value, one sentence says how they combine and in which order (a prefix and "unchanged", a default and an override, a cut and a refusal).
- [ ] Every spec this one cites, depends on or shares a surface with was read at its current text on the main branch.
- [ ] Each promise about timing or visibility ("at once", "always shown") agrees with those specs, and the agreeing line is cited.
- [ ] A change to a shared wrapper (a layout, a middleware, a base handler) lists every page or route it wraps, and each neighbour promise about those is checked.
- [ ] The requirement says which side enforces the rule and which side only helps (a client check, a library cut).
- [ ] No helper is described as a control.
- [ ] The requirement says who refuses a bad value and what the user sees instead.

## While building
- [ ] Every write path is listed: create, update, re-render, later assignment, attribute, bulk or import, server render and client render.
- [ ] The rule holds on each write path, or the list says why one is exempt.
- [ ] Each write path has one test of what reaches the receiver (the message, the request, the stored row), not the internal value.
- [ ] A parsed value (a URL, a path) is tested with the real parser the receiver uses, not with string checks alone.
- [ ] Every accepted row, after parsing, still points inside the target the rule allows (the same origin, the same folder).
- [ ] A non-string input that coerces to an accepted string (a number, an array, an object with its own string form) is refused or tested.
- [ ] Untrusted input never makes the whole page or component fail; only the value is refused.
- [ ] The change holds no partial copy of a rule another owner holds; it calls that rule or covers it in full.

## The test table
- [ ] Each limit has a row just inside and a row just outside it.
- [ ] A spelling refused in one part has a row showing it accepted in each part the check does not cover.
- [ ] Rows cover raw and encoded forms, and each letter case.
- [ ] Rows cover the first, middle and last place in the value, with the same list of places for every refused class.
- [ ] At the length limit, a refused spelling stands at the start, in the middle and at the end.
- [ ] Where the table is the conformance table for a second copy of the rule, its rows are generated from the same source as the exhaustive test, never by hand, and every generated case has a row.
- [ ] A weak copy of the rule, left incomplete on purpose, was written for each way the rows vary (one spelling only, one letter case only, one place only, a prefix only) and run against the table; each failed.
- [ ] Where a weak copy passed, the missing row was added.
- [ ] Each "seen failing first" row names the change that turns its test red, and every other place that repeats the same check and would keep the test green.

## Published claims
- [ ] Each phrase the rule replaced was searched for in the spec, plan, code comments, docs and published texts, and every copy was fixed.
- [ ] Every coverage claim states the exact bound the rows prove: "every spelling" only where the table is complete, "a sample" where it is not.
- [ ] No claim in the spec, PR or release notes is wider than the table.
- [ ] The reviewer brief lists the write paths, the check scopes and the neighbour specs, and asks the reviewer to break each.
