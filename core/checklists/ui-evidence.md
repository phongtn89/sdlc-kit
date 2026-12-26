# UI evidence

Load for any change visible in a browser: a new screen, or a screen whose markup, layout, copy, state or flow changes. Keyboard, focus and contrast checks are in `accessibility.md`.

## Which screens
- [ ] Every screen the change adds or changes is listed in the spec or the work record.
- [ ] The list holds each state the change makes reachable: empty, error, refused, disabled, saved and reopened, not only the happy path.
- [ ] A screen the change only passes through needs no screenshot, and the list says so.

## Screenshots
- [ ] There is a screenshot of every listed screen and state.
- [ ] Each one is taken from the running app at the head commit about to be pushed, on the build the project's checks use.
- [ ] Each one is taken at two widths: a desktop width above the layout breakpoint and a phone width.
- [ ] Images are full scale, not scaled previews; a scaled image is marked as such.
- [ ] Images show fixed test data only: never real customer data, tokens or internal addresses.
- [ ] Images are stored as evidence with an index that gives, per image, the screen, the state, the width and the commit.

## When there is a design
- [ ] The design source is recorded in the spec or mini-spec as a file and line or a link to the design frame or page.
- [ ] The design source itself was read, not a summary of it in a ticket or a message.
- [ ] A design inventory is written, one row per element of each built state.
- [ ] Each row gives the exact copy (quoted), the icon, the width and maximum width, the layout (row, stack or grid, columns, gaps) and the states.
- [ ] The inventory covers every section the change touches, including existing ones that now sit in a new layout.
- [ ] The inventory is checked in both directions: elements only in the design, and elements only in the build.
- [ ] No text is added that the design does not show; text the design removes is removed.
- [ ] Design-system tokens win over prototype-only values (fonts, base sizes, colours); spacing, columns, icons, copy and structure follow the design.
- [ ] There is a test per structural row: exact title, icon present, column count, order, absence of text the design omits.
- [ ] Each of those tests was written first and seen failing.
- [ ] The running app and the design were compared side by side at the same two widths.
- [ ] The inventory was walked row by row against the screenshots.
- [ ] Every difference is fixed, or written down as kept on purpose with its reason.
- [ ] The index names the design reference each image matches.

## In the PR and after review
- [ ] The PR lists each image with one line on what it shows.
- [ ] The PR names the design source and every difference kept on purpose.
- [ ] If images cannot be attached, the PR says where they are and stays a draft until they are attached.
- [ ] When a screen changes after review, its screenshots are taken again at the new head commit and replace the old ones.
