# UI unmount safety

Load for a user-interface change that adds or changes navigation, tabs, dialogs, keyed remounts or conditional rendering, or a component that starts work the user waits on.

## What can unmount
- [ ] Every component the change can unmount or remount is listed: a page switch, a tab, a changed key, a condition that turns false, a closed dialog or drawer.
- [ ] State changes of the parent area are listed too: a new route, a new layout or a new key above the component unmounts it as well.
- [ ] Paths that existed before the change and reach the same unmount are listed, not only the new one.

## Running work
- [ ] For each listed component, the work it can have running or waiting is written down.
- [ ] The list covers a request in flight, polling, a timer (a wait before retry, a debounce) and an operation id.
- [ ] The list covers a result the user must still see: a message, an inline error, a redirect.

## Kept or dropped
- [ ] Each item has a written decision in the spec or mini-spec: kept or dropped.
- [ ] An unsaved edit may be dropped; a command already sent to the server is never dropped.
- [ ] A dropped item says what the user sees when they come back.

## Where kept state lives
- [ ] Kept state is held outside the component that unmounts, in a store that outlives it; for example, a query or mutation cache keyed by the entity id.
- [ ] Kept state is keyed by the entity it belongs to, so switching entity shows that entity's own state.
- [ ] A wait is stored as its absolute end time, not as "seconds left".
- [ ] Results (a message, a redirect, a data refresh) are delivered by code that still runs after the unmount, not by a callback that dies with the component.
- [ ] Work that must finish (polling, then a redirect) is watched from a component that stays mounted while the user can still see the result.
- [ ] The double-submit guard holds across mounts: it reads the shared state, not only a flag inside the component.

## Tests
- [ ] Each test is written first and seen failing.
- [ ] For each kept item, a test starts the work, unmounts the component, mounts it again and checks the outcome.
- [ ] After the remount, the command still shows as running or waiting, and a second submit sends nothing.
- [ ] The result still arrives, including when it lands while the component is unmounted.
- [ ] A test shows that a running command stays with the entity that started it.
- [ ] One test runs at the shell level: start the work, switch page or tab, and check the outcome from there.

## Before the push
- [ ] Each kept command was tried in the running app: start it, leave, come back, check the outcome.
- [ ] A path that still loses state is written as a known limit in the spec and the PR.
