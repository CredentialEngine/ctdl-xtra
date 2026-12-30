# Owner's review of the spec mockups, pass 3, 2026-12-18

What the owner said about the four screens in `03-spec.md`, and what changes.

| # | Owner's point | Change |
|---|---|---|
| 1 | The inbox should appear in the left column, over the ruleset menu, with a small count of items still to review: a chip or circle in a reddish color, visible but not a harsh red | An **Inbox** line at the top of the left column with a soft red count chip. The bar under the top bar goes away |
| 2 | No "Why this row is in the inbox" box: whoever sends the item leaves an ordinary comment, which already shows its author | The reason box is dropped. The sender's message is a regular comment on the row |
| 3 | Show comments in their own boxes, like a one-column table with one comment per cell; today they run together on one line | The row's comments become a list with one cell per comment (author, role, when, text) |
| 4 | Previous and Next shouldn't look like buttons, should show only when the inbox is open, and should sit near the inbox on the left | Small arrows beside "13 of 40" in the inbox's header, only while it is open |
| 5 | Rather than only Previous and Next, a queue to look through and skip around in, like email: compact, on the left, easy to tab and scroll through. Show a concept or two | Two concepts: **A**, the inbox replaces the property list while open; **B**, the inbox sits above the property list as a short list that scrolls |
| 6 | The inbox isn't about AI. An engineer can send what they reviewed to a subject matter expert; an AI can send to an engineer or to experts | Items have a **sender** and go **to** a role (SME or engineer). Nothing in the inbox is AI-specific |
| 7 | Experts should be able to filter items by where they came from, and mark all of one sender's items (all from engineers, all from AI) as read | A "From" filter (everyone, people, AI, or one sender), unread dots, and "Mark all from ... as read" |

Spoken as "red" in the transcript; read as "read" in point 7 ("mark all of the engineer ones as read").
