"""Blind natural-answer regression cases, authored from the prompts and labels."""
import unittest
from app.modules.evaluation import extended_analytical_rules, extended_behavioral_rules
from app.modules.evaluation.extended_reference import evaluate
from app.modules.interviews.full_interview import build_questions

# Each expected index refers to the reference check, not overall correctness.
CASES=[
 ("data-scientist",3,"core","I'd divide the data by customer ID so each customer stays in one fold. The scaler learns its mean and variance from the training rows alone.",[0,1]),
 ("data-scientist",1,"partial","Recall shows what fraction of real rare positives we catch. Precision tells me how often our alerts are actually correct.",[0,1]),
 ("data-scientist",1,"partial","Recall is the overall percentage of correct predictions. Precision is another name for overall accuracy.",[]),
 ("data-scientist",1,"strong","I'd sweep the probability cutoffs on an untouched validation sample, then compare the cost of missed cases and spurious alarms.",[0,1]),
 ("data-scientist",5,"core","I'd score the old model and the new model on the very same independent test set. Bootstrap the paired differences to get a confidence interval.",[0,1]),
 ("data-scientist",5,"core","The old model got a lower score on its own particular test set. I'd announce the new one is better because the training loss is lower.",[]),
 ("data-scientist",6,"core","I'd watch incoming feature distributions for shifts. I'd roll back if the measured false-negative rate exceeded the agreed threshold.",[0,1]),
 ("data-scientist",6,"core","I'd check for a shift in the input distributions once a week.",[0]),
 ("data-scientist",2,"partial","I'd compare against the production model. Actually I would not compare against the production model. I would evaluate both on the same held-out test set.",[1]),
 ("data-scientist",4,"core","I'd look at how many actual minority-class cases are being missed in the confusion matrix. Then I'd sweep the thresholds and look at precision versus recall.",[0,1]),
 ("data-scientist",4,"core","I'd ignore the minority errors and maximize overall accuracy. I'd choose the threshold based entirely on accuracy.",[]),
 ("data-scientist",3,"strong","I'd run the evaluation again with the corrected train-test split. I'd check that all user IDs are disjoint across the two datasets.",[0,1]),
 ("financial-analyst",0,"core","I'd calculate how much of the overspend came from higher unit prices and how much was buying more units. I'd tie that total back to the actual invoices and approved budget.",[0,1]),
 ("financial-analyst",0,"core","I'd assume the supplier's prices went up. Then I'd tell leadership to ignore the original spending records.",[]),
 ("financial-analyst",1,"strong","I'd change one sales assumption at a time and see the effect on the forecast. I'd compare a pessimistic case, a central case and an optimistic case.",[0,1]),
 ("financial-analyst",2,"partial","First I'd make sure both reports cover the same month and book revenue on the same cutoff. Then trace the amounts back to the original invoices.",[0,1]),
 ("financial-analyst",3,"core","I'd compare what we predicted with what actually happened over the last few months. Then split the miss into units sold, selling price and timing.",[0,1]),
 ("financial-analyst",3,"core","I'd compare the forecasts with the actual results.",[0]),
 ("financial-analyst",4,"core","I'd discount the expected flows back to today using a common rate and horizon. I'd run sensitivity cases where the amounts or dates are different.",[0,1]),
 ("financial-analyst",4,"core","I'd simply pick whichever project has the largest undiscounted total cash flow, regardless of the timing.",[]),
 ("financial-analyst",5,"core","I'd report the difference was 20,000 dollars for March. I'd show the amounts supported by records separately from the estimates and unexplained remainder.",[0,1]),
 ("financial-analyst",5,"core","I'd say there is a problem and make the rest of the difference disappear.",[]),
 ("financial-analyst",6,"core","I'd reconcile the inputs back to the approved source records. Actually I would skip the input reconciliation completely. I'd stress-test the formula outputs and document the changes.",[1]),
 ("financial-analyst",1,"partial","I'd write down sales volume and average selling price. I'd record the source and the date we obtained each assumption.",[0,1]),
 ("behavioral",0,"core","On our first-semester statistics assignment I cleaned the responses in our spreadsheet. I was the one who corrected the duplicate entries for our project team.",[0,1]),
 ("behavioral",0,"core","Everyone did great and the project was complete. I am a leader.",[]),
 ("behavioral",1,"core","For our site I could build a new component or reuse an existing one. I reused the existing component because we only had two days left.",[0,1]),
 ("behavioral",2,"core","I ran the form tests and saw that each submission reached the database. Next time I'll add a checklist before deployment.",[0,1]),
 ("behavioral",3,"core","I'd ask my teammate to explain what was blocking them. We'd compare both designs against the assignment requirements. We'd agree to try one version and retest it together.",[0,1,2]),
 ("behavioral",3,"core","I'd tell the other teammate they were wrong and force my version on everyone.",[]),
 ("behavioral",4,"core","I'd compare due dates and the effect of delays. I'd finish the university assignment first because it's due tonight. I'd tell my teammate I'd deliver the code tomorrow and agree a new time.",[0,1,2]),
 ("behavioral",4,"partial","I'd confirm the due date with my teacher before deciding which task is urgent.",[0,1]),
 ("behavioral",4,"strong","If my group had a confirmed deadline a day earlier, I'd work on their assignment first and tell my other teammate I need another afternoon.",[0,1]),
 ("behavioral",5,"core","My teacher said my spreadsheet formulas used the wrong denominator. I changed the calculation and recalculated the table. Then I asked her to check the revised answer.",[0,1,2]),
 ("behavioral",6,"core","I forgot to include a source in my essay. I added the missing citation and made a source checklist for the next draft.",[0,1,2]),
 ("behavioral",2,"strong","Next time I'd add a step to review each receipt, because I previously spent an hour fixing duplicated costs.",[0,1]),
 ("behavioral",0,"partial","I personally wrote the project report. Actually I never wrote the project report. This was during our class project.",[1]),
 ("behavioral",3,"partial","I would ask my teammate to describe their concern. Actually I would never ask my teammate to describe their concern. I'd agree on the assignment's shared goal.",[1]),
]

def get_question(role,i,variant):
    q=build_questions("software-engineering" if role=="behavioral" else role,
                      "behavioral" if role=="behavioral" else "balanced","","entry")
    if variant=="core":
        return [x for x in q if x["kind"]=="core"][i]["text"]
    row=[x for x in q if x["kind"]=="follow-up"][i]
    return row["probe_"+variant]

def results():
    for role,i,v,answer,expected in CASES:
        spec=(extended_behavioral_rules if role=="behavioral" else extended_analytical_rules).RULES[role,i,v]
        got=evaluate(answer,get_question(role,i,v),spec)
        indices=[i for i,c in enumerate(got["checks"]) if c["detected"]] if got else []
        exact=all(c["evidence"] in answer for c in got["checks"] if c["detected"]) if got else False
        yield (role,i,v),answer,expected,indices,exact

class NaturalAnalyticalBehavioral(unittest.TestCase):
    def test_voice_cases(self):
        for key,answer,expected,indices,exact in results():
            with self.subTest(key=key,answer=answer):
                self.assertTrue(exact)
                self.assertEqual(expected,indices)

if __name__=="__main__":
    rows=list(results())
    print("CASES",len(rows),"PASS",sum(e==g and x for k,a,e,g,x in rows))
    for k,a,e,g,x in rows:
        if e!=g or not x: print(k, "expected",e,"got",g,repr(a))
