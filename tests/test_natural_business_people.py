"""Independently authored spoken-style examples from prompt + label review.

Synthetic evidence checks, not hiring assessments or medical advice. Cases
were fixed before the existing role patterns or their fixture answers were read.
"""
import unittest
from app.modules.evaluation.extended_reference import evaluate,registry
from app.modules.interviews.full_interview import build_questions

# label IDs are positional; every expected positive has a substantive spoken
# claim and every expected negative lacks that claim or contradicts it.
CASES=[
 # Civil: hold batch, reconcile missing paperwork.
 (("civil-engineer",3,"core"),"First I'd put that shipment in quarantine until the paperwork is cleared. Then I'd match the delivery note and batch certificates against the approved material specification.",[0,1]),
 (("civil-engineer",3,"core"),"I'd set the shipment aside and block it from being used until the certificates arrive.",[0]),
 (("civil-engineer",3,"core"),"I'd accept the delivery because the packaging looks fine, and keep work moving.",[]),
 (("civil-engineer",3,"core"),"I'd quarantine the batch while the certificates are missing. Actually I'd release the batch for use before the paperwork arrives. I'd compare the batch certificates against the approved material specification.",[1]),
 (("civil-engineer",2,"strong"),"I'd open a nonconformance report with the location and the failed inspection item. Then I'd follow the corrective work and arrange another inspection before closing it.",[0,1]),
 # Product: conversion and guardrail, segmented tickets.
 (("product-manager",4,"core"),"Well, I'd weigh the lift in conversion against the extra burden on support. I'd break the new tickets down by issue type and customer segment to see what's driving them.",[0,1]),
 (("product-manager",4,"core"),"I'd look at whether the conversion lift is worth the increase in support tickets.",[0]),
 (("product-manager",4,"core"),"Conversion is higher, so I would launch right away and forget the rest.",[]),
 (("product-manager",4,"core"),"I'd weigh the conversion increase against the extra support tickets. Actually I'd ignore the extra support tickets completely and launch on conversion alone. I'd group the tickets by issue type and affected users.",[1]),
 (("product-manager",2,"strong"),"I'd set a maximum acceptable increase in support tickets before we start. If we exceed that limit, I'd pause the rollout and investigate.",[0,1]),
 # Sales: buyer's business need/decision and useful next step.
 (("sales-executive",3,"core"),"I'd ask what business problem they need to solve and who's involved in making the purchase decision. I'd agree a discovery call with the buyer as the next step.",[0,1]),
 (("sales-executive",3,"core"),"Before anything else I'd clarify their business need and find out who approves the purchase.",[0]),
 (("sales-executive",3,"core"),"I'd send a contract immediately and demand an answer today.",[]),
 (("sales-executive",3,"core"),"I'd agree a discovery call with the buyer. Actually I'd choose the next step without agreeing anything with the buyer. I'd ask about their business need and decision process.",[0]),
 (("sales-executive",1,"strong"),"I'd agree a follow-up demo with them to settle the open question. We'd set next Tuesday as the date and confirm I'm responsible for sending the invitation.",[0,1]),
 # Support: next-action owner and realistic update commitment.
 (("customer-support",3,"core"),"I'd tell them the billing team owns the next investigation. I'd promise to get back to the customer with an update by tomorrow afternoon, even if we're still working on it.",[0,1]),
 (("customer-support",3,"core"),"I'd explain that the specialist support team will take ownership of the follow-up investigation.",[0]),
 (("customer-support",3,"core"),"I'd say it'll all be fine and end the call.",[]),
 (("customer-support",3,"core"),"I'd give the customer an update by tomorrow afternoon. Actually I'd refuse to give any update time. I'd explain the billing team owns the next action.",[0]),
 (("customer-support",2,"partial"),"I'd repeat the same steps the customer reported to check the problem is gone. Then I'd ask them to confirm the original issue is resolved.",[0,1]),
 # Medical officer, operational handover only.
 (("medical-officer",4,"core"),"I'd pull up the original entries and check them through the hospital's approved records process. I'd contact the team that owns the records to discuss the discrepancy.",[0,1]),
 (("medical-officer",4,"core"),"I'd verify the original records using the approved records procedure before drawing a conclusion.",[0]),
 (("medical-officer",4,"core"),"I'd choose the entry that looks most recent and overwrite the other one myself.",[]),
 (("medical-officer",4,"core"),"I'd check the original records using the approved procedure. Actually I'd ignore the original records and overwrite the entry. I'd discuss the discrepancy with the responsible records team.",[1]),
 (("medical-officer",0,"strong"),"I'd ask the receiving team to explicitly acknowledge they're taking the follow-up. I'd document the named owner and the agreed time in the handover record.",[0,1]),
 # HR: a personal mistake and concrete correction.
 (("general-hr",5,"core"),"I missed a deadline on a report I was responsible for. That was my mistake. I reorganized the work into daily milestones and checked the remaining dates with the team lead.",[0,1]),
 (("general-hr",5,"core"),"I made an error in the report I owned. I take responsibility for that.",[0]),
 (("general-hr",5,"core"),"Nobody ever told me anything was wrong, so I can't give an example.",[]),
 (("general-hr",5,"core"),"I made an error in the report I owned. Actually that mistake was entirely somebody else's responsibility. I corrected the report and checked the numbers against the source file.",[1]),
 (("general-hr",4,"strong"),"If the deadline moved or one task became much more urgent, I'd reconsider which task comes first. I'd let both affected teammates know about the revised priority and why.",[0,1]),
]


def exact_prompt(key):
    role,index,variant=key
    questions=build_questions(role,"balanced","","entry")
    if variant=="core":
        return [q for q in questions if q["kind"]=="core"][index]["text"]
    q=[q for q in questions if q["kind"]=="follow-up"][index]
    return q["probe_"+variant]


class NaturalBusinessPeopleTests(unittest.TestCase):
    def test_voice_like_answers_have_exact_supported_evidence(self):
        specs=registry()
        for key,text,expected in CASES:
            with self.subTest(key=key,text=text):
                result=evaluate(text,exact_prompt(key),specs[key])
                self.assertIsNotNone(result)
                observed=[i for i,c in enumerate(result["checks"]) if c["detected"]]
                self.assertEqual(observed,expected)
                for c in result["checks"]:
                    if c["detected"]:
                        self.assertIn(c["evidence"],text)


if __name__=="__main__":
    unittest.main()
