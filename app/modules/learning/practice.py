"""Guide-specific oral prompts and self-review notes, ordered by learning goal."""

PRACTICE = {
    "software-engineering/classes-and-objects": (
        ("What belongs to a cart class and what belongs to each cart instance?", "Share the operations such as add. Give each cart its own items and totals."),
        ("How would you create two carts and prove that adding a book changes only one?", "Initialize an empty list for each instance. Add to the first, then assert the second is empty."),
        ("Why might a new cart already contain a previous shopper’s book?", "A mutable list on the class is shared. Move its initialization into the instance constructor."),
    ),
    "software-engineering/encapsulation": (
        ("How does encapsulation protect a ticket inventory?", "Expose reserve and cancel operations that enforce the seat limits. Keep the raw count internal."),
        ("With three seats left, how should reserve handle requests for two and then two more?", "Accept the first request and leave one seat. Reject the second without changing the count."),
        ("Why can a public setter undermine a private seat count?", "A caller can skip availability checks or set a negative value. Validate every change through the same rules."),
    ),
    "software-engineering/inheritance": (
        ("What must a timed quiz preserve when it inherits from a quiz?", "It must accept the promised inputs and honor the base scoring and error rules."),
        ("How would you add a countdown to several quiz types?", "Give each quiz a timer component. Delegate timing to it and keep scoring separate."),
        ("A timed quiz rejects a valid score of zero. Why is that a problem for callers?", "It breaks the original contract. Run the base scoring tests against both types, including zero."),
    ),
    "software-engineering/polymorphism": (
        ("How can a receipt service support different senders without checking their types?", "Call the same send operation through a shared contract for arguments, results and failures."),
        ("How would you test receipt delivery without sending an email?", "Inject a test sender that records recipients and content. Verify the requested delivery."),
        ("What goes wrong if one sender raises on failure and another silently returns false?", "The caller may record a failed delivery as successful. Standardize failure behavior and test both implementations."),
    ),
    "software-engineering/abstraction": (
        ("Which promises should a book search operation expose?", "Define the accepted query, result format, ranking and tie rules. Keep storage details internal."),
        ("How would you replace a file scan with an index without changing search clients?", "Keep the interface stable and compare results for empty queries, ties and ordinary searches."),
        ("Why is returning a file offset as a book identifier risky?", "Offsets depend on storage and can change after a rewrite. Return a stable book ID."),
    ),
    "software-engineering/stacks-and-queues": (
        ("How does removal order differ between a stack and a queue?", "A stack returns the most recent item first. A queue returns the earliest item first."),
        ("Edits A, B and C arrive in order. Which two edits should Undo reverse and how?", "Push all three onto a stack. Pop C and then B, leaving A."),
        ("When would a first-in, first-out support queue be unfair?", "Urgent incidents can wait behind routine requests. Use priority with a waiting-time safeguard for older tickets."),
    ),
    "software-engineering/python": (
        ("How do Python lists, sets and dictionaries handle repeated tags?", "Lists retain occurrences, sets keep unique members and a dictionary can store a count per tag."),
        ("How would you count red, blue, red while preserving the first appearance of each tag?", "Increment a dictionary entry from zero for each tag. Iteration yields red twice by count, then blue once."),
        ("Why can converting a list to a set and back break a tag display?", "It loses repetitions and does not guarantee arrival order. Keep a list plus a seen set when order matters."),
    ),
    "software-engineering/relational-databases": (
        ("How do keys connect students and courses in a relational model?", "Identify each student and course by a primary key. Store their foreign keys together in enrollment rows."),
        ("How would you allow a student to repeat a course in a later term?", "Add a term identifier and enforce uniqueness on student, course and term together."),
        ("What breaks when two students share the name used as their enrollment key?", "Their records may merge or conflict. Use stable student IDs and retain names for display."),
    ),
    "software-engineering/sql": (
        ("How do WHERE and ORDER BY affect a SQL result differently?", "WHERE selects qualifying rows. ORDER BY sorts those rows using the specified keys."),
        ("How would you fetch the five newest completed submissions?", "Filter by completed status, order by submission time descending and ID descending, then limit to five."),
        ("Why might the fifth submission change when multiple timestamps tie?", "Time alone leaves equal rows unordered. Use a unique secondary sort key to make the choice deterministic."),
    ),
    "software-engineering/transactions": (
        ("What does atomicity mean when moving a reservation?", "Release the old seat and claim the new one in a single transaction. Commit both or roll back both."),
        ("Your new seat is taken after you release the old one. How do you recover?", "Check whether the claim succeeded before committing. Roll back the release if the claim failed."),
        ("Why can two transactions both think the last seat is available?", "Both can read the same initial state. Make the claim conditional on availability and check the affected row count."),
    ),
    "software-engineering/testing": (
        ("What makes a boundary test useful for an eligibility rule?", "It checks where the outcome changes through the public operation and exposes off-by-one errors."),
        ("Which results do you expect for scores 79, 80 and 81 with a minimum of 80?", "Reject 79 and accept both 80 and 81. Assert all three outcomes."),
        ("Why would testing only scores 60 and 90 miss a strict comparison bug?", "Both comparisons agree away from the cutoff. Exactly 80 distinguishes greater than from greater than or equal."),
    ),
    "software-engineering/version-control": (
        ("What does a Git commit record and how is it linked to history?", "It identifies a snapshot and its parent commits, with metadata and a message describing the change."),
        ("How would you trace a failing test back to a change from last week?", "Find known good and bad revisions. Test intermediate revisions to narrow the range, then inspect the first failure."),
        ("What is the review cost of combining a bug fix with formatting across many files?", "Unrelated differences hide behavior changes and complicate reversal. Keep the test and fix together and format separately."),
    ),
    "web-development/html-and-css": (
        ("Which parts of a responsive form belong in HTML and which in CSS?", "Use HTML for labels, inputs and logical order. Use CSS for columns, spacing and breakpoints."),
        ("How would you adapt a two-column form to a narrow phone?", "Stack each label with its input in document order. Let widths shrink and error messages wrap."),
        ("How can CSS reordering make keyboard navigation confusing?", "Tab follows document order even when the visual order changes. Compare focus order at narrow widths and 200 percent zoom."),
    ),
    "web-development/accessibility": (
        ("What makes a button usable without a mouse or sight?", "Provide a meaningful accessible name, keyboard activation, a visible focus indicator and an announced state."),
        ("How would you communicate microphone mute state to a screen reader user?", "Use a native toggle button with a stable name such as Mute and update aria-pressed as the state changes."),
        ("Why is a red border insufficient when a login field fails validation?", "Color alone gives no explanation. Link a specific text error to the field and ensure it is announced."),
    ),
    "web-development/javascript": (
        ("Why can a JavaScript request finish after a later request?", "Network and processing times differ. Starting an asynchronous request first gives no completion order guarantee."),
        ("A user picks two roles quickly. How do you keep the second summary visible?", "Track a request ID for each choice and update the view only if the response still belongs to the current selection."),
        ("How could an older failed request hide a successful role summary?", "An unguarded error handler can overwrite it. Check the ID for errors and loading cleanup too, then test reversed completion order."),
    ),
    "web-development/http-and-apis": (
        ("What do an HTTP method, resource and response status each describe?", "The method expresses the operation, the resource identifies its target and the status reports the outcome."),
        ("How should a role selector handle a successful empty list versus a temporary server error?", "Show an empty state for a valid empty list. Preserve choices and offer retry on temporary failure."),
        ("Why can a resolved fetch promise still lead to an invalid role list?", "HTTP failures can resolve normally. Check the status before treating a response body as role data."),
    ),
    "data-science-ai/queries": (
        ("How does filtering rows differ from filtering groups in an aggregate query?", "WHERE filters input rows before grouping. HAVING filters the groups after aggregation."),
        ("How would you list roles with at least ten completed interviews?", "Filter to completed sessions, group by role and use HAVING COUNT(*) >= 10."),
        ("Why might counting scores understate the number of completed sessions?", "COUNT(score) skips null scores. Compare with COUNT(*) to see how many completed sessions lack evaluation."),
    ),
    "data-science-ai/joins": (
        ("How do INNER JOIN and LEFT JOIN differ when a candidate has no interviews?", "Both produce matching pairs. LEFT JOIN also keeps the unmatched candidate with NULL interview fields. INNER JOIN drops that candidate."),
        ("How would you find customers with no orders, including customers who just registered?", "Start with customers, LEFT JOIN orders on customer ID and keep rows where the non-null order ID is NULL. This identifies unmatched customers."),
        ("How do duplicate matches change the result when one customer has three orders, and how would you count customers?", "The join produces three rows for that customer. Count distinct customer IDs for people and non-null order IDs for orders. COUNT(*) also counts an unmatched left row."),
    ),
    "data-science-ai/data-manipulation": (
        ("How is a missing score different from a recorded zero?", "Zero is an observation. Missing means the value is unknown or absent. Establish the reason before filling it."),
        ("What is the mean of zero, eighty and a missing score if you use only observed scores?", "Divide eighty by two to get forty. Report that two out of three scores were observed."),
        ("What bias could filling every missing score with zero introduce?", "The mean falls to about 26.7. If missing means ungraded, that understates performance. Keep raw values and document the rule."),
    ),
    "behavioral/collaboration": (
        ("How do you separate your contribution from the team’s achievement?", "Name the shared objective, your specific action and how colleagues used it to achieve the result."),
        ("Two developers expect different response formats. How would you help them agree?", "Create an example response, review both screens against it and confirm the integrated result together."),
        ("Why might a verbal agreement on field names fail during integration?", "Types or optional fields may still differ. Capture examples for missing data and check both implementations."),
    ),
    "behavioral/conflict-resolution": (
        ("How would you frame a technical disagreement without blaming a teammate?", "State the shared goal, each person’s concern and objective criteria for choosing an approach."),
        ("One colleague wants a page rewrite. Another suspects duplicate requests. How would you decide?", "Measure the baseline, remove the duplicate request in a small trial and compare timing with the target."),
        ("When would a quick performance fix be a poor compromise?", "If measured results still miss the target or maintenance costs remain high, compare a broader change against those costs."),
    ),
    "behavioral/ownership": (
        ("What distinguishes taking ownership from simply reporting a problem?", "Identify the gap, take an appropriate next step, involve the right owner and verify the outcome."),
        ("You find a broken demo link just before a presentation. What do you do?", "Verify the replacement, update the shared guide if authorized and ask a teammate to test access independently."),
        ("Why might a link that works on your device still fail for the audience?", "Your account may have extra access. Test with the intended permissions and add a pre-event link check."),
    ),
    "behavioral/star-examples": (
        ("What does each part of a STAR interview answer contribute?", "Situation sets context, task gives responsibility, action describes your decisions and result shows the outcome."),
        ("How would you use STAR to describe shortening a team presentation?", "Explain the time limit, your task, how you timed sections and combined slides, and the rehearsal result."),
        ("What is lost when most of a STAR answer describes the background?", "The interviewer cannot judge your decisions or impact. Shorten context and add an observable result attributable to your action."),
    ),
    "hr-general/strengths-and-weaknesses": (
        ("What makes a stated strength credible to an interviewer?", "Connect a relevant ability to a specific action and an outcome you can support."),
        ("How would you describe a habit of asking for feedback too late?", "Acknowledge the cost, explain your early draft reviews and describe the missing requirement caught before implementation."),
        ("Why can presenting perfectionism as a weakness sound evasive?", "A label alone hides the actual limitation. Explain a real cost, a changed habit and how you check progress."),
    ),
}
