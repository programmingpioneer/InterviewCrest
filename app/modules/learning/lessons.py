"""Original practice lessons. Separate from approved question publications."""
from html import escape
from pathlib import Path
from .planned_topics import find_topic
from .practice import PRACTICE
from .catalog import BY_SLUG

SOURCES = ["https://docs.python.org/3/tutorial/classes.html","https://docs.python.org/3/tutorial/datastructures.html","https://www.postgresql.org/docs/current/tutorial.html","https://developer.mozilla.org/en-US/docs/Learn_web_development","https://nationalcareers.service.gov.uk/careers-advice/interview-advice/the-star-method","https://docs.ollama.com/api/chat","https://docs.ollama.com/capabilities/structured-outputs","https://docs.python.org/3/library/unittest.html","https://git-scm.com/book/en/v2/Getting-Started-What-is-Git%3F"]
ROWS = """software-engineering/classes-and-objects|0|A class defines how instances behave. An instance holds its own state unless you deliberately share data at class level. Start an explanation by naming the state and the operations that change it.|Create two shopping carts. Add a book to one and check the other. If both change, look for a shared list defined on the class.|How would you prove that two carts are independent?|Putting mutable state on the class when each instance needs its own copy.
software-engineering/encapsulation|0|Encapsulation puts rules next to the data they protect. Give callers a small set of operations that preserve those rules. In Python an underscore signals internal use but does not enforce privacy.|An event has ten seats. A reserve operation checks availability before changing the count. A public count setter would let a caller bypass that rule.|What should happen if someone requests a negative number of seats?|Making a field private while exposing a setter that accepts invalid values.
software-engineering/inheritance|0|Inheritance lets a specialized class reuse and override behavior. Before extending a class, ask whether callers can use the new type wherever they use the original. Prefer delegation when the goal is only to share one operation.|A timed quiz can extend a quiz if it still supports the same scoring contract. A timer is a component of the quiz, so store it as a field.|How would you test a subclass against the original contract?|Using inheritance for code reuse when the subclass cannot honor the original contract.
software-engineering/polymorphism|0|Polymorphism lets a caller request the same operation from different objects. In Python, objects can satisfy that contract without sharing a base class. Be explicit about inputs, return values and failure behavior.|A receipt service calls send on either an email sender or a test sender. The receipt code stays unchanged when you switch implementations.|What must both senders do when delivery fails?|Assuming matching method names guarantee matching behavior.
software-engineering/abstraction|0|An abstraction gives callers a useful operation while hiding decisions they do not need to make. Decide which details can vary and which promises must remain stable.|A search function accepts a phrase and returns ranked books. You can replace a file scan with an index while keeping the same ordering rules for ties.|Which search details should remain visible to callers?|Exposing implementation details that callers must change whenever storage changes.
software-engineering/stacks-and-queues|1|A stack removes the newest item first. A queue removes the oldest. Choose the order by tracing the user experience, then choose the container. Python lists work well for stack operations at the end. A deque supports efficient removal from the front.|Undo actions A and B in reverse order, B then A. Serve requests A and B in arrival order, A then B.|Why might a support desk need more than a simple queue?|Choosing a container before deciding which item must be removed next.
software-engineering/python|1|Use a list for ordered items, a set for unique membership and a dictionary for keyed lookup. Explain how duplicate input should behave before choosing. Converting a sequence to a set loses its original ordering guarantee.|To count repeated tags, increment a value in a dictionary. A set would tell you which tags occurred but would discard their frequencies.|How would you preserve the first occurrence of each tag?|Using a set when you must preserve arrival order or repeated values.
software-engineering/relational-databases|2|A relational design records facts in tables and uses keys to connect them. Start with the meaning of one row. Choose a stable identifier and describe which relationships are optional.|Store one student per student row. Use an enrollment table with student and course identifiers. A unique pair prevents duplicate enrollment in the same course when repeat terms are excluded.|How would you represent repeat enrollments across terms?|Using display names as identifiers when two people can share the same name.
software-engineering/sql|2|A query should state the rows you need and the columns you want back. Filtering decides which rows qualify. Sorting decides their order. A limit alone does not guarantee which rows appear first.|For the newest five submissions order by submission time descending, then by a unique ID descending. The second key resolves equal timestamps.|How would you make a latest-results query deterministic?|Using LIMIT without an explicit ordering and a tiebreaker.
software-engineering/transactions|2|A transaction groups changes into one unit of work. Commit makes a successful unit permanent. Rollback cancels its uncommitted changes. Atomicity alone does not settle every race between concurrent writers.|When moving a seat reservation, release the old seat and reserve the new one together. If the new seat is already taken, roll back so the old reservation survives.|What if two users request the last seat at once?|Treating two separately committed writes as one operation.
software-engineering/testing|7|A useful test describes a behavior through a public operation. Arrange an input, perform the action and check an observable outcome. Include a boundary case that would distinguish the right behavior from a plausible mistake.|A scholarship requires a score of at least 80. Test 79, 80 and 81. The middle value catches an accidental strict comparison.|Which test would detect a change from at least to greater than?|Checking only the happy path and missing the boundary where behavior changes.
software-engineering/version-control|8|A Git commit records a snapshot and links it to its history. Keep one logical change together so a reviewer can understand its purpose and a later developer can trace a regression.|Stage a failing test and its fix together. Keep a separate formatting change in another commit so the behavioral difference is easy to review.|How would you isolate a regression introduced last week?|Combining unrelated work in one commit, which makes review and diagnosis harder.
web-development/html-and-css|3|HTML expresses meaning and structure. CSS controls presentation. Start with a logical reading order, then use a responsive layout that can change columns without disrupting keyboard navigation.|Place a form label immediately before its associated input. A wide layout can align fields in two columns. At narrow widths stack them in the same reading order.|How would you check the layout at 200 percent zoom?|Reordering controls visually while leaving their keyboard order confusing.
web-development/accessibility|3|A control needs a clear name, a visible focus indicator and a keyboard interaction that matches its purpose. Native buttons supply activation behavior. Provide a text explanation for errors so color is not the only cue.|Tab through a login form without a mouse. Trigger an invalid submission and check that the error is announced and linked to its input.|How would you make a microphone toggle understandable without sight?|Adding an icon-only action without an accessible name.
web-development/javascript|3|An asynchronous operation may finish after the user has changed their selection. Track which request is current and render only its result. Treat loading, empty and error states separately.|A user selects two roles quickly. The first request finishes last. Compare its request identifier with the current one before replacing the second role summary.|How would you test responses arriving out of order?|Letting a slow response replace the results for a newer selection.
web-development/http-and-apis|3|HTTP requests describe a method, a resource and optional data. A response supplies a status and often a body. A fetch promise can resolve for an HTTP error, so check the status before using the payload.|A role selector receives an empty list with status 200. Explain that no roles are available. For a temporary server error offer retry and preserve previous choices.|How should a client distinguish an empty list from a failed request?|Assuming a resolved request means the server accepted the operation.
data-science-ai/queries|2|Decide what one result row represents before aggregating. Filter individual rows before grouping and filter groups after calculating totals. Distinguish a count of rows from a count of non-null values.|Group completed interviews by role. Count all completed sessions and separately count non-null scores to reveal how many sessions were evaluated.|Why can the two counts differ?|Using COUNT(column) as a row count when that column can contain NULL.
data-science-ai/joins|2|An inner join returns matching pairs. A left join also keeps unmatched left rows with nulls on the right. Check the number of possible matches per key before summing any amount.|A candidate with three interviews appears three times after a join. Count distinct candidate IDs for people or count the matched interview IDs for sessions.|How would you include candidates with zero interviews?|Counting COUNT(*) after a LEFT JOIN when you mean to count matching right-side rows. Use COUNT(interviews.id) when that ID is non-null for every match.
data-science-ai/data-manipulation|1|Cleaning data starts with explicit rules for missing values, duplicates and types. Keep raw input available and count how many rows each rule changes. A missing score carries a different meaning from zero.|Given scores 0, 80 and missing, the mean of observed scores is 40. Replacing missing with zero changes the denominator and the conclusion.|When would you keep an incomplete row?|Replacing missing values with zero without checking what missing means.
behavioral/collaboration|4|A teamwork answer should show both the shared goal and your individual contribution. Give just enough context to explain the problem, then describe a concrete action and how the team responded.|In a group project two screens expected different data formats. I wrote a sample response and reviewed it with both developers. We connected the screens in the next session.|How did you check that everyone understood the agreement?|Describing only what the team did and leaving your own contribution unclear.
behavioral/conflict-resolution|4|Describe the disagreement in terms of the decision the team faced. Explain what mattered to each person, how you compared options and what you learned. Avoid assigning motives to colleagues.|We disagreed about rebuilding a slow page. I timed the existing requests and proposed fixing the duplicate fetch first. We retested before deciding on further changes.|What evidence would have changed your recommendation?|Explaining the disagreement without saying how you evaluated the alternatives.
behavioral/ownership|4|Choose a story where you noticed a gap and took responsibility for the next step. Explain what authority you had, when you involved others and how you confirmed the problem was resolved.|I noticed an outdated demo link before a presentation. I verified the new link, updated our guide and asked a teammate to open it from another device.|What did you change to prevent a repeat?|Claiming responsibility for an outcome without explaining how you checked it.
behavioral/star-examples|4|Use situation and task to explain the stakes. Spend most of the answer on your actions. End with a result you can support and explain how you know it happened.|Our presentation exceeded the time limit. I timed each section and combined repeated slides. In rehearsal the team finished within the limit and left time for questions.|Which part of the outcome came from your own action?|Spending most of the answer on context and rushing through your actions and result.
hr-general/strengths-and-weaknesses|4|Pick a strength relevant to the job and show it through an example. For a weakness describe a real limitation, a habit you adopted and evidence of progress. Keep the claim proportional to your experience.|I used to wait until the end of a project to ask for feedback. I started sharing an early draft. In the next project a teammate caught a missing requirement before implementation.|How will you know whether the new habit keeps working?|Giving a polished label without a concrete example or improvement step."""
LESSONS = {}
for line in ROWS.splitlines():
    slug, source, concept, example, prompt, mistake = line.split("|")
    title = find_topic(*slug.split("/"))[-1].title
    LESSONS[slug] = dict(title=title, concept=concept, example=example,
                         prompt=prompt, mistake=mistake, source=SOURCES[int(source)])

def directory_links(category=None):
    groups = {}
    for key, row in LESSONS.items():
        slug = key.split("/")[0]
        if category and slug != category:
            continue
        name = escape(row["title"])
        summary = escape(row["concept"].split(". ", 1)[0].rstrip(".") + ".")
        aliases = ' data-search="sql joins"' if key == "data-science-ai/joins" else ""
        if category:
            card = (f'<li class="topic-card curriculum-card"{aliases}><div><h3>{name}</h3><p>{summary}</p></div>'
                    f'<a class="button secondary" data-lesson href="/learning-hub/{key}" aria-label="Read {name} guide">Read guide</a>'
                    f'<a class="button" href="/topic-interview?topic={key}" aria-label="Practice {name}"><svg width="16" height="16" aria-hidden="true"><use href="/v2-static/guide-icons.svg#mic"/></svg>Practice</a></li>')
        else:
            card = f'<li class="topic-card"{aliases}><a data-lesson href="/learning-hub/{key}">{name}</a><p>{summary}</p></li>'
        groups.setdefault(slug, []).append(card)
    return "".join(
        f'<section class="lesson-group" data-group="{BY_SLUG[slug].group}">'
        + (f'<h3>{escape(BY_SLUG[slug].name)}</h3>' if not category else "")
        + f'<ul class="topic-cards">{"".join(cards)}</ul></section>'
        for slug, cards in groups.items()
    )


JOIN_EXAMPLE = """<div class="join-example">
<div><table><caption>Candidates</caption><thead><tr><th scope="col">id</th><th scope="col">name</th></tr></thead>
<tbody><tr><td>1</td><td>Ada</td></tr><tr><td>2</td><td>Ben</td></tr></tbody></table>
<table><caption>Interviews</caption><thead><tr><th scope="col">id</th><th scope="col">candidate_id</th></tr></thead>
<tbody><tr><td>10</td><td>1</td></tr><tr><td>11</td><td>1</td></tr></tbody></table></div>
<pre><code>SELECT c.name, COUNT(i.id) AS interviews
FROM candidates AS c
LEFT JOIN interviews AS i
  ON i.candidate_id = c.id
GROUP BY c.id, c.name;</code></pre>
<p>Ada has two interviews and Ben has zero. A LEFT JOIN keeps Ben's candidate row with NULL interview fields.
COUNT(i.id) ignores that NULL. An INNER JOIN would leave Ben out.</p>
</div>"""


def lesson(slug):
    if slug not in LESSONS:
        return ""
    row = {k:escape(v) for k,v in LESSONS[slug].items()}
    worked = JOIN_EXAMPLE if slug == "data-science-ai/joins" else f"<p>{row['example']}</p>"
    questions = "".join(
        f'<li><p>{escape(question)}</p><details><summary>Answer outline</summary>'
        f'<p>{escape(outline)}</p></details></li>'
        for question, outline in PRACTICE[slug]
    )
    if slug == "software-engineering/encapsulation":
        template = Path(__file__).resolve().parents[2] / "templates" / "encapsulation-guide.html"
        return (template.read_text(encoding="utf-8").replace("{{QUESTIONS}}", questions)
                .replace("{{SCENARIO}}", row["example"]).replace("{{SOURCE}}", row["source"]))
    return f"""<article class="study-lesson">
    <section id="core-concept" class="auth-card topic-content"><h2>1. Core concept</h2><p>{row['concept']}</p></section>
    <section id="worked-example" class="auth-card topic-content"><h2>2. Worked example</h2>{worked}
    <a class="study-link" href="{row['source']}" rel="noreferrer" target="_blank">Further reading</a>
    </section>
    <section id="sample-questions" class="auth-card topic-content"><h2>3. Sample interview questions</h2>
    <ol class="guide-prompts">{questions}</ol></section>
    <section id="common-mistake" class="auth-card topic-content"><h2>4. Common mistake</h2><p>{row['mistake']}</p></section>
    </article>"""
