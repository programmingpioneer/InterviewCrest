"""Independent natural spoken-answer cases, authored from prompt/labels alone.

These are synthetic engineering examples, not candidate data or a
representative human-graded benchmark.
"""
import unittest
from app.modules.interviews.guest_content import fallback_questions
from app.modules.interviews.full_interview import EXTRAS, PROBES
from app.modules.evaluation.extended_web_rules import RULES
from app.modules.evaluation.extended_reference import evaluate
from app.modules.evaluation.web_developer_reference import detect_web_developer

# role, question slot, prompt variant, natural answer, expected criterion indices
CASES = [
    # Frontend: existing three core questions
    ("frontend",0,"original","I'd crank browser zoom up to 200 percent, make sure the page can scroll down to the submit button instead of clipping it, then tab through the fields in the visual order.",[0,1,2]),
    ("frontend",0,"original","I would zoom the browser to 200 per cent and look at the page again.",[0]),
    ("frontend",0,"original","I would turn off browser zoom and stop the page from scrolling. The user can just use the mouse.",[]),
    ("frontend",1,"original","I'd deliberately delay the first fetch until after the second one finishes. Give each selection a sequence number and ignore any response whose number isn't current. Then assert that the role we see on screen is still the second choice.",[0,1,2]),
    ("frontend",1,"original","I'd make the first network call take longer than the second so I can reproduce the bug.",[0]),
    ("frontend",1,"original","I would display whichever response arrives last, because it must be the latest selection.",[]),
    ("frontend",2,"original","I'd use a real button with the accessible name Mute microphone, set aria-pressed to reflect its current mute state, and check that both Enter and Space work with the keyboard.",[0,1,2]),
    ("frontend",2,"original","I'd label the button Mute microphone using aria-label.",[0]),
    ("frontend",2,"original","I'd use an unlabeled div with an onclick and only change its background color.",[]),
    # Frontend: followup and extra-core variants
    ("frontend",0,"partial","At two hundred percent I want the fields to wrap onto the next line without horizontal scrolling, and I would scroll to make sure I can still reach the submit button.",[0,1]),
    ("frontend",0,"strong","I'd tab through the controls in order and then shrink the viewport to see that the form wraps without horizontal overflow.",[0,1]),
    ("frontend",1,"partial","I'd fake the network so request A is held for a couple seconds and B returns immediately, then release A after B.",[0,1]),
    ("frontend",1,"strong","Make an old request complete after the newer one and exercise the sequence-number check. Then verify the selected role still shows B.",[0,1]),
    ("frontend",2,"partial","Give it an accessible name that says Mute microphone and use aria-pressed so the assistive technology announces whether it is on or off.",[0,1]),
    ("frontend",2,"strong","Navigate to the toggle using Tab and press Space and Enter. With a screen reader running, listen for the announced pressed or muted state changing.",[0,1]),
    ("frontend",3,"core","I'd reproduce it by tabbing to the menu and trying Enter and Space. Inspect whether the trigger is an actual button with aria-expanded reflecting whether the menu is open.",[0,1]),
    ("frontend",3,"strong","Tab to the menu and open it with Enter. Then press Escape and check focus returns to the button.",[0,1]),
    ("frontend",5,"core","Leave what the user typed in the inputs and announce the error through a live region. Let them retry the request safely without accidentally submitting it twice.",[0,1]),
    ("frontend",6,"core","Check the layout at a narrow phone width and a desktop width, including horizontal overflow. Try the interaction with both touch and keyboard.",[0,1]),
    ("frontend",6,"core","Just check one screenshot on desktop, don't touch any of the controls.",[]),
    ("frontend",2,"partial","The icon already looks like a mic. No screen-reader label and no state announcement are necessary.",[]),
    # Backend: existing three core questions
    ("backend",0,"original","For a successful request with no records return HTTP 200 and an empty array, and show an empty state. A 503 outage is an error, so keep their selection intact and give them an option to retry.",[0,1,2]),
    ("backend",0,"original","An HTTP 200 with an empty list is still a successful request, not a service failure.",[0]),
    ("backend",0,"original","Return 500 whenever nothing matches and show the same empty result when the server is actually down.",[]),
    ("backend",1,"original","Both requests can read the same available seat before either writes. I'd update the seat inside a database transaction with a where clause that requires it to still be free. Fire two requests together and verify one was successful and there is only one reservation in the database.",[0,1,2]),
    ("backend",1,"original","The issue is that the two requests both read the last free seat before either writes.",[0]),
    ("backend",1,"original","Read the seat first, then let both requests create a reservation. We don't need a transaction.",[]),
    ("backend",2,"original","Use an enrollment join table containing student ID, course ID and term ID. Put a composite unique constraint on all three columns so the same combination cannot appear twice.",[0,1,2]),
    ("backend",2,"original","The enrollment row needs a term identifier.",[0]),
    ("backend",2,"original","Make student ID and course ID unique together for every term, and don't store the term.",[]),
    # Backend: followup and extra-core variants
    ("backend",0,"partial","Respond with status 200 and just an empty JSON array; show a no results found message in the client.",[0,1]),
    ("backend",0,"strong","Only retry a temporary 503 or a network timeout. Use exponential backoff with jitter and cap the number of attempts.",[0,1]),
    ("backend",1,"partial","Use a conditional SQL update so it claims the seat atomically only if available. If zero rows changed, reject that request because the seat is already taken.",[0,1]),
    ("backend",1,"strong","Launch two requests concurrently for the same seat and assert one succeeds and one fails; then query the database to see exactly one reservation and no free seats.",[0,1]),
    ("backend",2,"partial","I would have an enrollment row with student ID and course ID; term ID is also in the composite key.",[0,1]),
    ("backend",2,"strong","Insert the same student, course and term again and check it fails a unique constraint. Repeat with a different term and expect it to succeed.",[0,1]),
    ("backend",3,"core","Send an idempotency key with the order and return the original result when the key is reused. Enforce uniqueness on that key in a database transaction so concurrent requests cannot create two orders.",[0,1]),
    ("backend",3,"strong","Submit the identical idempotency key twice and verify both calls resolve to the same order. Query the database and assert a single row was created.",[0,1]),
    ("backend",4,"core","Use a short connection timeout and return a temporary unavailable response if the DB can't be reached. When the service comes back, retry only safe operations with bounded backoff.",[0,1]),
    ("backend",6,"core","Start a request trace and find the span contributing most of the latency. Inspect the database query plan and external dependency timings.",[0,1]),
    ("backend",1,"partial","First check if the seat is free, then let both requests write independently. A lock would only slow it down.",[]),
    ("backend",0,"strong","Retry every error in a tight infinite loop, including invalid requests.",[]),
    ("frontend",2,"original","I would give the microphone button an accessible name. I would remove the accessible name from that button.",[]),
    ("backend",1,"original","I would lock the seat row in a transaction before updating it. I would let both requests reserve the seat.",[]),
    ("frontend",5,"core","I would preserve entered form values when the request returns an error. I would discard all form values.",[]),
    ("backend",0,"strong","I would retry only temporary failures with backoff up to a fixed limit. I would retry forever.",[1]),
]

def question_and_result(role, index, variant, answer):
    if variant=="original":
        question=fallback_questions(role,"balanced","")[index]
        return detect_web_developer(answer,question)
    if variant=="core":
        prompt=EXTRAS[role][index-3][0]
    elif index<3:
        prompt=PROBES[role][index][variant=="strong"]
    else:
        probes=[
            ("What is the first concrete action you would take in that scenario?", "What would you test to make sure that approach worked?"),
            ("What assumption would you check before acting?", "What trade-off would make you change the approach you just described?")]
        prompt=probes[index-3][variant=="strong"]
    return evaluate(answer,prompt,RULES[(role,index,variant)])


class NaturalWebRoleTests(unittest.TestCase):
    def test_independent_spoken_examples(self):
        for role,index,variant,answer,expected in CASES:
            with self.subTest(role=role,slot=index,variant=variant,answer=answer):
                coverage=question_and_result(role,index,variant,answer)
                actual=[i for i,c in enumerate(coverage["checks"]) if c["detected"]]
                self.assertEqual(actual,expected)
                for check in coverage["checks"]:
                    if check["detected"]:
                        self.assertIn(check["evidence"],answer)

    def test_scoped_negation_does_not_credit_denied_action(self):
        # Added after broadening, to protect the scope of affirmative
        # subordinate failure phrasing; not counted in the independent corpus.
        checks = [
            ("backend",3,"core","I would not enforce uniqueness on that key in a database transaction so concurrent requests cannot create two orders.",[]),
            ("backend",4,"core","Do not use a short connection timeout if the DB can't be reached.",[]),
            ("backend",4,"core","Use a short connection timeout if the database can't be reached. I would wait forever.",[]),
            ("frontend",1,"original","I would ignore the latest request ID because old responses are correct.",[]),
        ]
        for role,index,variant,answer,expected in checks:
            with self.subTest(role=role,slot=index,variant=variant):
                coverage=question_and_result(role,index,variant,answer)
                self.assertEqual([i for i,c in enumerate(coverage["checks"]) if c["detected"]],expected)


if __name__=="__main__":
    unittest.main()
