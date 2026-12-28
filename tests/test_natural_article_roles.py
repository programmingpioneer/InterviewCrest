"""Independently authored, voice-like article practice examples.

Expected indices are qualitative reviewer judgments against the published labels;
these are synthetic engineering checks, not human-calibrated scoring data.
Examples were authored before inspecting article regexes or original fixtures.
"""
import unittest
from app.modules.interviews.article_interview import article_questions
from app.modules.evaluation.extended_reference import evaluate_question

# (article, quick main question index, spoken answer, expected criterion indices)
CASES=[
    ("star",0,"For our lab project I was in charge of putting together the data sheet. We only had one afternoon left before submission.",(0,1)),
    ("star",0,"We had about two hours left before the report was due. That's the situation.",(1,)),
    ("star",0,"I was very confident and everything turned out brilliantly.",()),
    ("star",0,"I was responsible for the presentation. Actually someone else did all the work. We had a firm Friday deadline.",(1,)),
    ("star",1,"We could either poll the whole class or talk with five students. I went with the smaller interviews to meet the deadline at the cost of a less representative sample.",(0,1)),
    ("star",2,"I checked the finished sheet against the teacher's marking guide. Next time I'd ask the teacher for early feedback.",(0,1)),

    ("conflict",0,"We both wanted the assignment finished by Friday. One of us wanted slides and the other wanted a written report so we disagreed over the format.",(0,1)),
    ("conflict",0,"Our common aim was to turn in the group project on time.",(0,)),
    ("conflict",0,"They were useless, so I just told everyone that I was right.",()),
    ("conflict",1,"I asked her what was making the other plan difficult. We tried both versions on the same dataset and compared how many errors they made.",(0,1)),
    ("conflict",1,"I heard out my teammate's concern. Then I ignored every piece of evidence and went with my favorite.",(0,)),
    ("conflict",2,"I wrote down what we'd decided in the group's shared notes. The next day I checked in with the teammate to see if the concern was resolved.",(0,1)),

    ("caching",0,"When everyone asks for the popular item just after expiry, they all see a miss at practically the same time. Every request hits the origin separately, causing a spike in database traffic.",(0,1)),
    ("caching",0,"A bunch of requests miss the same expired entry at once.",(0,)),
    ("caching",0,"A stampede is when every caller gets a cache hit and the database receives a single request.",()),
    ("caching",1,"Let the first caller fill that key and have the other callers reuse its result. Add a random offset to the expiry duration so different keys don't all expire together.",(0,1)),
    ("caching",1,"Every caller should generate its own refresh in parallel. Set an identical TTL so the keys all expire together.",()),
    ("caching",2,"It's fine for a public product description that's allowed to be a minute old. I'd record how many requests reach the database and the p95 response time.",(0,1)),
    ("caching",2,"Serve a stale result only if a slight delay is safe. But for the current balance that requires up-to-date data, always serve the stale copy. Watch database traffic and p95 latency.",(1,)),

    ("bottlenecks",0,"First work out which endpoint got slower and whether it's only the tail latency. Then look at a trace of that request and see which span accounts for most of the elapsed time.",(0,1)),
    ("bottlenecks",0,"I'd check which route is affected and what percentile rose.",(0,)),
    ("bottlenecks",0,"Always upgrade the server first and assume the database caused it.",()),
    ("bottlenecks",1,"Look at the SQL logs as the result list gets bigger, and count how many repeated lookups are made per row. If that's the issue, prefetch the related records in one query.",(0,1)),
    ("bottlenecks",1,"N plus one is a single efficient join, so add a separate query for every item.",()),
    ("bottlenecks",2,"Run the same request mix with the same traffic volume before and after. Compare the error rate as well as how long requests take.",(0,1)),

    ("encapsulation",0,"Think of an account whose balance is kept private rather than letting other code write it directly. The account balance must stay at or above zero.",(0,1)),
    ("encapsulation",0,"The balance field is private and changes through the account's own methods.",(0,)),
    ("encapsulation",0,"I would expose balance as a public field and let it go negative whenever a caller chooses.",()),
    ("encapsulation",1,"Reject a withdrawal that asks for more money than the available balance. That rejected request leaves the stored amount exactly as it was.",(0,1)),
    ("encapsulation",1,"Check if the requested withdrawal exceeds the funds and reject it. Then deduct it from the balance anyway.",(0,)),
    ("encapsulation",2,"Try withdrawing an amount greater than the balance and make sure the balance hasn't moved. Return a copy of the collection instead of a writable pointer to your internals.",(0,1)),
    ("encapsulation",2,"I would give every caller a writable reference to the private collection so they can change it directly.",()),

    ("common-mistakes",0,"I'd give my actual answer in the first sentence. If the interviewer hasn't said what they mean by fast, I'd ask them whether they care about latency or throughput.",(0,1)),
    ("common-mistakes",0,"Start with a direct response to what they asked.",(0,)),
    ("common-mistakes",0,"I would recite everything I know, even if the question is unclear.",()),
    ("common-mistakes",1,"I'd say that I made a timetable for our three-person group. For example, I moved the testing task to Tuesday so we could submit on Wednesday.",(0,1)),
    ("common-mistakes",1,"Our group did everything. I am great at teamwork.",()),
    ("common-mistakes",2,"Check the finished assignment using the marking guide. If I'm unsure, I'd say so and explain what I'd examine to find out.",(0,1)),

    ("clear-wording",0,"I prepared the handoff sheet. My responsibility was gathering the missing dates from each teammate.",(0,1)),
    ("clear-wording",0,"I wrote the report.",(0,)),
    ("clear-wording",0,"We were amazing and I helped with lots of stuff.",()),
    ("clear-wording",1,"I'd name the checklist I wrote, and say we used it so all handoff fields were completed before leaving.",(0,1)),
    ("clear-wording",1,"The team got better. That's pretty much all.",()),
    ("clear-wording",2,"I checked the finished report against the submission requirements. Only quote numbers if I've measured them; otherwise describe the observed result.",(0,1)),
    ("clear-wording",2,"I checked my result with the test output. I made up a percentage to sound more impressive.",(0,)),

    ("improve-your-answer",0,"I'd pick the feedback that said my example didn't explain the trade-off. I'd add the decision I actually made and why the time constraint mattered.",(0,1)),
    ("improve-your-answer",0,"The feedback showed that I left out the result, so I'd focus on that.",(0,)),
    ("improve-your-answer",0,"Memorize a flashy answer generated by somebody else.",()),
    ("improve-your-answer",1,"Say the same question out loud again and record the two versions. Put both transcripts side by side and check where the second explains more clearly.",(0,1)),
    ("improve-your-answer",1,"Move to another question without checking how the first one went.",()),
    ("improve-your-answer",2,"Read the new answer against the original feedback and confirm that the missing detail is now included. Pick just one further gap to work on next.",(0,1)),
]

# Narrow-negation exceptions must not turn a second, denied action into evidence.
CASES.extend([
    ("caching",1,"Do not add a random offset to the expiry duration so different keys don't all expire together.",()),
    ("improve-your-answer",0,"I would not pick feedback that said my example didn't explain the trade-off.",()),
])

def results():
    for slug,index,text,expected in CASES:
        q=article_questions(slug,False)[index]
        cov=evaluate_question(q,text)
        actual=tuple(i for i,c in enumerate(cov["checks"]) if c["detected"])
        yield slug,index,text,expected,actual,cov["checks"]

class NaturalArticleCases(unittest.TestCase):
    def test_natural_answers_match_expected_labels(self):
        for slug,index,text,expected,actual,checks in results():
            with self.subTest(article=slug,index=index,answer=text):
                self.assertEqual(actual,expected,[(c["label"],c["evidence"]) for c in checks])
                for c in checks:
                    if c["detected"]:
                        self.assertIn(c["evidence"],text)

if __name__=="__main__":
    failures=0
    for slug,index,text,expected,actual,checks in results():
        if expected!=actual:
            failures+=1
            print(slug,index,expected,actual,"\n ",text,"\n ",[(c["label"],c["evidence"]) for c in checks])
    print("BASELINE",len(CASES)-failures,"/",len(CASES))
