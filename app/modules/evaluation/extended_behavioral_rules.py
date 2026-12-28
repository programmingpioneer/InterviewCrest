"""Behavioral interview extension: observable example wording, not traits.

Criteria apply equally to projects, classes, volunteering or paid work. A
candidate does not need a professional employment history or numerical result.
The evaluator recognizes explicit statements; it cannot verify that an event
occurred, infer personality, assess confidence, or predict hiring outcomes.
"""
ROLE = "behavioral"
RULES = {}
CASES = []


def rule(index, variant, outline, checks, correct, partial, incorrect, adversarial=()):
    key = (ROLE, index, variant)
    assert key not in RULES
    RULES[key] = {"outline": outline, "checks": [
        {"label": label, "pattern": pattern, **({"reject": reject} if reject else {})}
        for label, pattern, reject in checks
    ]}
    CASES.extend([
        (key, correct, tuple(range(len(checks)))),
        (key, partial, (0,)),
        (key, incorrect, ()),
        *[(key, text, tuple(expected)) for text, expected in adversarial],
    ])


# Original main Q0: personal problem-solving contribution.
rule(0, "partial",
    "Describe your own action in a concrete example, even from a class, family responsibility, volunteer task or personal project. Name the task or artifact you worked on; distinguish your contribution from the team's work.",
    [
        ("States a personal action with a concrete object",
         r"\bI\s+(?:personally\s+)?(?:wrote|built|tested|created|compared|changed|reviewed|organized|prepared|designed|implemented|fixed|documented|analyzed|checked|researched|revised|coordinated|scheduled|resolved|called|contacted|calculated|collected|presented)\s+(?:the\s+|a\s+|an\s+|our\s+|my\s+)?(?:test cases?|tests?|prototype|report|presentation|schedule|checklist|budget|dataset|records|data|code|program|application|website|lesson plan|design|model|document|plan|project plan|survey|experiment|inventory|customer(?:\s+request)?|teammate|volunteer|assignment|procedure|request|invoice|query|calculation|interview|meeting|timeline)\b",
         r"\b(?:someone else|another teammate|the entire team)\s+did\s+(?:all|the entire)\s+(?:of\s+)?(?:the\s+)?(?:work|task|project)\b"),
        ("Places that contribution in a specific situation",
         r"\b(?:during|for|while working on|as part of|in)\s+(?:a\s+|the\s+|my\s+|our\s+)?(?:class|school|university|personal|group|team|volunteer|community|course|work|client|student)\s+(?:project|assignment|presentation|task|activity|event|experiment|initiative|report|request)\b|\b(?:when|while)\s+(?:our|the|a|my)\s+(?:team|group|project|class|client)\s+(?:faced|needed|had|was|missed|struggled with|encountered)\s+(?:a\s+|an\s+|the\s+)?(?:deadline|problem|error|bug|delay|request|issue|conflicting requirements|tight schedule)\b",
         None),
    ],
    "I built a prototype. During our class project, a deadline was approaching.",
    "I built a prototype.",
    "We worked hard. Teamwork and action and results.",
    [
      ("I personally wrote a report, but someone else did all the work. In our class assignment, there was a problem.", (1,)),
      ("I did not build a prototype. My confidence is excellent.", ()),
    ])

rule(0, "strong",
    "Describe observable evidence of your result: a test, checklist, record, completed deliverable or feedback against a clear goal. If appropriate, compare it with the intended or earlier result. A specific qualitative check is sufficient.",
    [
        ("Identifies a concrete check or artifact",
         r"\b(?:I\s+)?(?:checked|reviewed|ran|tested|collected|verified|examined|used|recorded|compared|would check|would review|would run|would collect|would verify|would examine|would use)\s+(?:the\s+|a\s+|an\s+|our\s+|my\s+)?(?:completed report|test results?|regression test|acceptance checks?|survey responses?|feedback forms?|feedback from the teacher|feedback from the user|attendance records?|submission receipt|support tickets?|sample records?|error logs?|budget records?|completion checklist|experiment results?|prototype demonstration|measurement results?)\b",
         r"\b(?:guess|invent|fabricate)\s+(?:the\s+)?(?:results|measurements|evidence|numbers)\b"),
        ("Compares with a concrete expected outcome or baseline",
         r"\b(?:compare|compared|check|checked|verify|verified|measure|measured|assess|assessed)\s+(?:the\s+)?(?:actual|new|final|completed|recorded|observed)\s+(?:result|results|output|work|delivery|response|time|performance|score|error count|outcome|report)\s+(?:against|with|to)\s+(?:the\s+|a\s+|our\s+)?(?:expected|original|previous|agreed|target|baseline|required)\s+(?:result|results|goal|output|outcome|time|score|requirements|criteria|baseline|deadline|plan|performance)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:expected|agreed|original|target)\s+(?:result|goal|outcome|criteria)\b"),
    ],
    "I checked the completed report. I compared the final output against the agreed requirements.",
    "I checked the completed report.",
    "Everybody felt happy, so I guess the results.",
    [
      ("I checked the test results but fabricate evidence. I compared the final result against the expected outcome.", (1,)),
      ("Do not check test results. Trust me because I am successful.", ()),
    ])

# Original main Q1: alternatives and decision rationale.
rule(1, "partial",
    "Give one specific decision. State the chosen approach and another plausible approach, then explain a concrete constraint that made your choice reasonable.",
    [
        ("Names a specific choice and alternative",
         r"\bI\s+(?:chose|selected|used|decided to use|would choose|would select|would use)\s+(?:the\s+|a\s+|an\s+)?(?:written checklist|shorter schedule|simpler design|shared document|small prototype|manual review|automated test|spreadsheet|sample survey|group discussion|direct conversation|practice session|revised plan|phone call|email|incremental delivery|existing tool|step-by-step plan|online meeting|focused test|small experiment)\s+(?:instead of|rather than|over)\s+(?:the\s+|a\s+|an\s+)?(?:\w+\s+){0,5}\w+\b",
         r"\b(?:chose|selected)\s+(?:randomly|by coin toss)\b"),
        ("Gives a concrete reason for the choice",
         r"\b(?:because|so that|to avoid|to reduce|given)\s+(?:the\s+|a\s+|our\s+|my\s+)?(?:deadline was close|deadline was approaching|time was limited|budget was limited|resources were limited|other task depended on it|team needed feedback|client needed an update|assignment was due|task was due|error risk was high|scope was smaller|requirements were clear|team had limited time|we had limited time|we had a tight deadline|we had limited resources|we needed early feedback|the cost was lower|rework would be costly|feedback was urgent|customers were waiting|team needed an answer)\b",
         r"\b(?:because|since)\s+(?:I\s+)?(?:felt like it|picked randomly)\b"),
    ],
    "I chose a shared document instead of a long meeting. Because the deadline was approaching, we needed an answer.",
    "I chose a shared document instead of a long meeting.",
    "I chose randomly because I am talented.",
    [
      ("I chose a shared document instead of a long meeting, but chose randomly. Because time was limited, I accepted it.", (1,)),
      ("I did not choose a shared document instead of a meeting.", ()),
    ])

rule(1, "strong",
    "Identify a concrete change in deadline, budget, risk, requirements or evidence that would alter your decision. Explain the different option you would take and the practical reason for switching.",
    [
        ("Names a changed decision constraint",
         r"\b(?:if|when|once)\s+(?:the\s+|our\s+|my\s+|a\s+)?(?:deadline|budget|requirements|scope|resources|priority|workload|risk|time limit|cost|traffic|expected outcome|team capacity|available time|delivery time)\s+(?:changes|changed|increases|increased|decreases|decreased|moves forward|becomes tighter|becomes stricter|is extended|is reduced|is cut|is exceeded|is delayed|exceeds|is at risk|is too short|is too high|becomes urgent)\b",
         None),
        ("Explains the alternative and its practical consequence",
         r"\bI\s+would\s+(?:switch to|choose|use|prioritize|select|adopt|move to)\s+(?:the\s+|a\s+|an\s+)?(?:simpler plan|different approach|smaller scope|smaller prototype|direct conversation|written checklist|shorter meeting|earlier deadline|automated process|manual review|phased delivery|another option|revised schedule|alternative plan|group discussion|existing tool|reduced scope)\s+(?:because|to\s+(?:reduce|save|meet|avoid|limit|protect|prevent|address))\s+(?:\w+\s+){0,8}\w+\b",
         r"\b(?:switch|change|choose)\s+(?:randomly|without reason)\b"),
    ],
    "If the budget is reduced, I would revisit my choice. I would choose a smaller scope to reduce cost.",
    "If the budget is reduced, I would revisit my choice.",
    "Nothing changes my decision. Switch randomly.",
    [
      ("If the deadline changes, I would choose a revised schedule to meet the new date but switch randomly.", (0,)),
      ("I have no idea.", ()),
    ])

# Original main Q2: verification and an improvement.
rule(2, "partial",
    "Name the result you expected and a specific observation or check that supports it. Use a test, review, completion record, rubric, feedback, or actual measurements; avoid inventing outcomes.",
    [
        ("Performs or proposes a concrete verification",
         r"\b(?:I\s+)?(?:checked|tested|reviewed|verified|measured|compared|would check|would test|would review|would verify|would measure|would compare)\s+(?:the\s+|a\s+|an\s+|our\s+|my\s+)?(?:test results?|completed assignment|completed report|submission receipt|feedback forms?|survey responses?|user feedback|teacher feedback|customer feedback|acceptance checklist|marking rubric|sample records?|error logs?|recorded measurements?|delivery time|task completion|working prototype|budget records?)\b",
         r"\b(?:invent|fabricate|guess)\s+(?:the\s+)?(?:results|measurements|evidence|completion)\b"),
        ("Connects the check with a defined success criterion",
         r"\b(?:compare|compared|check|checked|verify|verified|confirm|confirmed)\s+(?:the\s+)?(?:actual|completed|final|observed|recorded|new)\s+(?:outcome|result|output|deliverable|report|work|response|score|time|delivery)\s+(?:against|with|to)\s+(?:the\s+|a\s+|our\s+)?(?:expected|agreed|original|required|planned|target)\s+(?:outcome|result|output|requirements|deadline|criteria|goal|score|delivery|time|rubric)\b|\b(?:check|checked|verify|verified|confirm|confirmed)\s+(?:that\s+)?(?:the\s+)?(?:assignment|task|project|deliverable|report)\s+(?:was\s+)?(?:completed|submitted|finished|accepted)\s+(?:by|before|on)\s+(?:the\s+)?(?:agreed|planned|required)?\s*(?:deadline|due date|time)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:requirements|acceptance criteria|deadline)\b"),
    ],
    "I checked the completed assignment. I confirmed the assignment was submitted by the deadline.",
    "I checked the completed assignment.",
    "It felt right. I invented the results.",
    [
      ("I checked the completed assignment, but guess the results. I confirmed the assignment was submitted by the deadline.", (1,)),
      ("I never reviewed the test results.", ()),
    ])

rule(2, "strong",
    "Describe a specific change you would make when repeating the task. Explain the delay, error risk, missing feedback, unclear requirement or other practical issue that motivates it.",
    [
        ("Suggests a concrete, feasible change for next time",
         r"\b(?:next time|if I repeated (?:it|the task|the project))\s*,?\s*I\s+(?:would\s+)?(?:add|start|use|write|create|schedule|ask for|prepare|request|test|document|share|clarify|review|collect|check)\s+(?:a\s+|an\s+|the\s+|my\s+|our\s+)?(?:checklist|earlier feedback|feedback|review meeting|smaller prototype|focused test|timeline|test cases?|earlier test|schedule|shared document|requirements|acceptance criteria|progress update|backup plan|sample data|clear instructions|shorter plan|project plan|deadline|teacher's feedback)\b",
         r"\b(?:repeat|use)\s+(?:the\s+)?same\s+(?:mistake|error)\b"),
        ("Explains the specific problem the improvement addresses",
         r"\b(?:to\s+(?:reduce|avoid|prevent|catch|improve|clarify|meet)|because\s+(?:we|I|the team)\s+(?:had|faced|missed|needed|experienced))\s+(?:the\s+|a\s+|an\s+|our\s+|my\s+)?(?:rework|delay|late feedback|missed deadline|error risk|duplicate work|unclear requirements|misunderstanding|conflict|communication gap|missing information|test failure|mistake|reporting error|late submission|tight deadline|time pressure|conflicting priorities)\b",
         None),
    ],
    "Next time I would ask for earlier feedback to reduce rework.",
    "Next time I would use a checklist.",
    "Just do better and repeat the same mistake.",
    [
      ("Next time I would use a checklist to avoid rework, but repeat the same mistake.", (1,)),
      ("Next time I would not use a checklist.", ()),
    ])

# Main Q3: disagreement scenario.
rule(3, "core",
    "Keep the disagreement grounded in a shared task. Invite the other viewpoint, compare alternatives using agreed requirements or evidence, agree on a next action and verify the outcome. A hypothetical classroom team example is valid.",
    [
        ("Invites and clarifies the other viewpoint",
         r"\b(?:ask|asked|invite|invited|listen to|listened to|hear|heard|clarify|clarified|discuss|discussed)\s+(?:the\s+|my\s+|our\s+|a\s+|both\s+)?(?:teammate(?:'s)?|other person(?:'s)?|other student(?:'s)?|partner(?:'s)?|team member(?:'s)?|both sides?|other side(?:'s)?)\s+(?:to explain\s+)?(?:their\s+|the\s+)?(?:viewpoint|view|concerns?|reasoning|proposal|perspective|position|approach|preferences|ideas?|priorities)\b",
         r"\b(?:dismiss|ignore|reject)\s+(?:the\s+|my\s+|their\s+|a\s+)?(?:other\s+)?(?:viewpoint|concerns?|perspective|opinions?|teammate)\b"),
        ("Compares options against shared evidence or goals",
         r"\b(?:compare|compared|evaluate|evaluated|test|tested|review|reviewed|discuss|discussed)\s+(?:the\s+|our\s+|both\s+)?(?:two\s+|different\s+|proposed\s+)?(?:options|alternatives|approaches|proposals|ideas|solutions)\s+(?:against|using|based on|with)\s+(?:the\s+|our\s+|a\s+)?(?:shared goals?|agreed criteria|assignment requirements|project requirements|test results?|actual evidence|available data|deadline|budget|requirements|evidence)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:evidence|requirements|shared goal)\b"),
        ("Agrees on a next action and checks the outcome",
         r"\b(?:agree|agreed|settle|settled|decide|decided|choose|chose)\s+(?:together\s+)?(?:on|to try|to use)\s+(?:a\s+|the\s+|our\s+)?(?:next step|small experiment|trial|test|prototype|revised plan|compromise|shared plan)\b.{0,80}\b(?:review|check|verify|measure|confirm|reviewed|checked|verified|measured|confirmed)\s+(?:the\s+|our\s+|its\s+)?(?:result|outcome|progress|feedback|effect|success|completion)\b",
         r"\b(?:impose|force)\s+(?:my\s+|the\s+)?decision\b"),
    ],
    "I would ask my teammate to explain their concerns. Compare both options using the assignment requirements. Agree on a small experiment and review the outcome.",
    "I would ask my teammate to explain their concerns.",
    "Ignore the teammate and impose my decision.",
    [
      ("Ask my teammate to explain their concerns, but dismiss their concerns. Compare both options using the assignment requirements.", (1,)),
      ("I would not ask my teammate to explain their concerns.", ()),
    ])

rule(3, "partial",
    "Begin with a constructive, concrete conversation. Ask the teammate to explain the concern and identify the shared task goal or decision that the conversation needs to resolve.",
    [
        ("Asks for or listens to the teammate's specific concern",
         r"\b(?:ask|asked|invite|invited|listen to|listened to|hear|heard|clarify|clarified|discuss|discussed)\s+(?:the\s+|my\s+|our\s+|a\s+|both\s+)?(?:teammate(?:'s)?|other person(?:'s)?|other student(?:'s)?|partner(?:'s)?|team member(?:'s)?|both sides?|other side(?:'s)?)\s+(?:to explain\s+)?(?:their\s+|the\s+)?(?:viewpoint|view|concerns?|reasoning|proposal|perspective|position|approach|preferences|ideas?|priorities)\b",
         r"\b(?:dismiss|ignore|reject)\s+(?:the\s+|my\s+|their\s+|a\s+)?(?:other\s+)?(?:viewpoint|concerns?|perspective|opinions?|teammate)\b"),
        ("Agrees or clarifies a shared decision goal",
         r"\b(?:clarify|identify|agree on|confirm|define|write down|state|restate)\s+(?:the\s+|our\s+|a\s+)?(?:shared|common|agreed|specific|actual)\s+(?:goal|objective|requirement|decision|problem|task|deadline|success criterion|issue)\b",
         r"\b(?:ignore|dismiss|skip)\s+(?:the\s+)?(?:shared|common|agreed)\s+(?:goal|objective|requirement)\b"),
    ],
    "Ask my teammate to explain their viewpoint. Clarify our shared goal.",
    "Ask my teammate to explain their viewpoint.",
    "Insist I am right and dismiss the teammate.",
    [
      ("Ask my teammate to explain their viewpoint but ignore their viewpoint. Clarify our shared goal.", (1,)),
      ("Do not clarify our shared goal.", ()),
    ])

rule(3, "strong",
    "Check the proposed solution against the shared task criteria. Ask the teammate whether the agreed action addressed the original concern, or review a small comparison/test result together.",
    [
        ("Checks the agreed action against an objective goal",
         r"\b(?:test|check|verify|compare|review|confirm)\s+(?:the\s+|our\s+)?(?:agreed|proposed|selected|chosen|new)\s+(?:solution|approach|plan|change|action|prototype)\s+(?:against|with|using|based on)\s+(?:the\s+|our\s+)?(?:shared goals?|agreed criteria|expected result|assignment requirements|project requirements|test cases?|acceptance criteria|requirements|deadline|evidence)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:shared goals?|requirements|agreed criteria)\b"),
        ("Follows up with the teammate about the original concern",
         r"\b(?:ask|check with|follow up with|confirm with|review with|talk to|consult)\s+(?:the\s+|my\s+|our\s+)?(?:teammate|other student|other person|team member|partner|team)\s+(?:about|whether|if|to confirm|that)\s+(?:the\s+|our\s+|their\s+)?(?:original\s+)?(?:concern|problem|disagreement|goal|decision|solution|action)\s+(?:was\s+|is\s+|has been\s+)?(?:addressed|resolved|met|clear|agreed|acceptable|working|helpful)\b",
         r"\b(?:ignore|avoid|skip)\s+(?:the\s+)?(?:teammate|other person's feedback|follow-up conversation)\b"),
    ],
    "Check the agreed solution against the assignment requirements. Ask my teammate whether their original concern was addressed.",
    "Check the agreed solution against the assignment requirements.",
    "Assume silence means agreement; ignore the teammate.",
    [
      ("Check the agreed solution against the assignment requirements, but ignore requirements. Ask my teammate whether their original concern was addressed.", (1,)),
      ("Do not check the agreed solution against the assignment requirements.", ()),
    ])

# Main Q4: urgent commitments.
rule(4, "core",
    "Compare real deadlines, impact, dependencies and available capacity before prioritizing. Explain which commitment takes precedence and why. Inform the affected people, agree on an updated plan for the second task, and follow through.",
    [
        ("Compares urgency or impact for the commitments",
         r"\b(?:compare|assess|check|review|evaluate|clarify|identify)\s+(?:the\s+|both\s+|their\s+)?(?:deadlines|due dates|urgency|impact|dependencies|risks|time requirements|available capacity)\s+(?:of|for|between|and|or)\s+(?:the\s+|our\s+|both\s+|two\s+)?(?:tasks|commitments|deadlines|projects|assignments|requests|dependencies|impact|urgency|risks|time requirements|available capacity)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:deadlines|impact|dependencies|requirements)\b"),
        ("Prioritizes a commitment for a stated reason",
         r"\b(?:prioritize|choose|complete|handle|start with|work on|address)\s+(?:the\s+)?(?:task|commitment|assignment|request|project)\s+(?:with\s+(?:the\s+)?(?:earliest deadline|highest impact|highest risk|closest deadline|most dependencies|blocking dependency)|that\s+(?:blocks another task|is due first|has the earliest deadline|affects the most people|has the greatest impact|is more urgent))\b",
         r"\b(?:pick|prioritize|choose)\s+(?:a\s+|the\s+)?(?:task|assignment|request)\s+(?:randomly|by preference alone)\b"),
        ("Communicates the trade-off and updates the other commitment",
         r"\b(?:inform|notify|tell|contact|update|communicate with|discuss with)\s+(?:the\s+|my\s+|our\s+)?(?:stakeholders|team|teammates|teacher|instructor|partner|client|customer|people affected|task owner)\b.{0,90}\b(?:agree|renegotiate|reschedule|request|offer|set|propose)\s+(?:on\s+)?(?:a\s+|the\s+|an\s+)?(?:new deadline|updated deadline|revised timeline|new timeline|extension|revised plan|updated plan|realistic deadline|alternative time)\b",
         r"\b(?:hide|ignore|avoid)\s+(?:the\s+)?(?:delay|deadline|stakeholder|team)\b"),
    ],
    "Compare the deadlines for both assignments. Prioritize the task that is due first. Inform the teacher and request an extension.",
    "Compare the deadlines for both assignments.",
    "Pick a task randomly and hide the delay.",
    [
      ("Compare the deadlines for both assignments, then ignore deadlines. Prioritize the task that is due first.", (1,)),
      ("I would not compare the deadlines for both tasks.", ()),
    ])

rule(4, "partial",
    "Check whether the deadlines, dependencies, effort, or impact are as urgent as initially stated. Confirm the facts with the teacher, teammate, owner or a reliable work record before committing.",
    [
        ("Identifies a specific priority assumption",
         r"\b(?:confirm|verify|check|clarify|identify|review|question)\s+(?:the\s+|our\s+|both\s+)?(?:actual\s+|assumed\s+|expected\s+|required\s+|real\s+|shared\s+)?(?:deadlines|due dates|task dependencies|estimated effort|available time|relative urgency|impact of delay|task impact|delivery time|resource availability|available capacity|other commitment's deadline)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:deadlines|due dates|dependencies|estimated effort)\b"),
        ("Validates the assumption against a reliable source",
         r"\b(?:confirm|verify|check|clarify|discuss|review)\s+(?:the\s+|our\s+|both\s+)?(?:deadline|deadlines|due date|due dates|task priority|priority|effort estimate|estimated effort|dependency|dependencies|available time|impact)\s+(?:with|against|using|from)\s+(?:the\s+|my\s+|our\s+)?(?:teacher|instructor|teammate|task owner|project owner|stakeholder|client|calendar|assignment instructions|project schedule|published dates|actual records?)\b",
         r"\b(?:guess|assume)\s+(?:the\s+)?(?:deadline|priority|due date|effort)\b"),
    ],
    "Check the estimated effort. Confirm the deadline with the instructor.",
    "Check the estimated effort.",
    "Guess the deadline and get started.",
    [
      ("Check the estimated effort. Confirm the deadline with the instructor, but guess the deadline.", (0,)),
      ("Do not check the estimated effort.", ()),
    ])

rule(4, "strong",
    "Describe what would make you change priorities, such as an earlier confirmed deadline, increased impact, a blocked dependency or limited capacity. Explain the changed sequence and how you would protect or renegotiate the other commitment.",
    [
        ("Names a consequential change in priority",
         r"\b(?:if|when|once)\s+(?:the\s+|a\s+|our\s+|another\s+|one\s+)?(?:deadline|due date|task impact|impact|priority|dependency|risk|available time|capacity|estimated effort|other commitment)\s+(?:moves forward|becomes earlier|becomes urgent|changes|changed|increases|decreases|is reduced|is at risk|blocks another task|becomes blocked|is delayed|is confirmed)\b",
         None),
        ("Changes the sequence and communicates the other commitment",
         r"\b(?:reprioritize|prioritize|reschedule|reorder|switch to|complete first|choose)\s+(?:the\s+|a\s+|another\s+)?(?:other|urgent|affected|first|second|higher priority|blocking|earlier)\s+(?:task|commitment|assignment|request|project)\b.{0,90}\b(?:inform|notify|contact|tell|update|agree with|renegotiate with|discuss with)\s+(?:the\s+|my\s+|our\s+)?(?:teacher|team|task owner|stakeholder|client|teammate|people affected|instructor)\b",
         r"\b(?:hide|ignore|avoid)\s+(?:the\s+)?(?:stakeholder|teacher|team|delay|deadline)\b"),
    ],
    "If the deadline moves forward, I would reprioritize. Prioritize the urgent assignment and inform the teacher.",
    "If the deadline moves forward, I would reprioritize.",
    "Switch priorities whenever I feel like it and hide the delay.",
    [
      ("If the deadline moves forward, I would reprioritize. Prioritize the urgent assignment and inform the teacher, but hide the delay.", (0,)),
      ("The deadline is normal and I am flexible.", ()),
    ])

# Main Q5: feedback.
rule(5, "core",
    "Name a specific piece of feedback from a teacher, peer, mentor, customer or reviewer. Explain the concrete action you took, and show how you checked improvement using an example, test, review, or actual result.",
    [
        ("States specific feedback from an identifiable context",
         r"\b(?:the|my|a|our)\s+(?:teacher|instructor|mentor|teammate|peer|reviewer|supervisor|customer|user|colleague|classmate)\s+(?:said|noted|pointed out|explained|suggested|recommended|told me|gave feedback)\s+(?:that\s+|to\s+)?(?:my\s+|our\s+|the\s+)?(?:report|presentation|code|design|instructions|explanation|schedule|assignment|test|prototype|communication|documentation|plan|process|answer|calculation|work|deliverable)\s+(?:needed|was|were|lacked|contained|had|could use|required|should include|should have)\s+(?:\w+\s+){0,10}\w+\b",
         r"\b(?:ignored|dismissed)\s+(?:the\s+|my\s+|their\s+)?feedback\b"),
        ("Describes an action taken to improve",
         r"\bI\s+(?:revised|rewrote|updated|changed|practiced|practised|added|tested|corrected|reorganized|redesigned|reworked|clarified|simplified|checked|improved|prepared)\s+(?:the\s+|my\s+|a\s+|our\s+)?(?:report|presentation|code|design|instructions|explanation|schedule|assignment|tests?|prototype|communication|documentation|plan|process|answer|calculation|work|deliverable|examples?|checklist|draft)\b",
         r"\bI\s+(?:ignored|dismissed)\s+(?:the\s+|my\s+|their\s+)?feedback\b"),
        ("Checks an observable change or seeks follow-up feedback",
         r"\bI\s+(?:compared|checked|verified|tested|reviewed)\s+(?:the\s+|my\s+|our\s+)?(?:revised|new|updated|final|corrected)\s+(?:report|presentation|assignment|code|design|plan|output|result|prototype|work|document|answer)\s+(?:against|with|using)\s+(?:the\s+|a\s+|my\s+|our\s+)?(?:feedback|rubric|requirements|marking criteria|original|previous result|test results?|checklist|acceptance criteria)\b|\bI\s+(?:asked|requested|sought|collected|received)\s+(?:the\s+|my\s+|our\s+|a\s+)?(?:teacher|instructor|mentor|teammate|peer|reviewer|supervisor|customer|user|colleague|classmate)?\s*(?:for\s+)?(?:follow-up|further|new|additional)\s+feedback\b",
         r"\b(?:invented|fabricated)\s+(?:the\s+)?(?:improvement|feedback|result|measurement)\b"),
    ],
    "My teacher said my presentation needed clearer examples. I revised the presentation. I checked the revised presentation against the rubric.",
    "My teacher said my presentation needed clearer examples.",
    "I am excellent at everything and ignored the feedback.",
    [
      ("My teacher said my presentation needed clearer examples. I ignored the feedback, yet I revised the presentation.", ()),
      ("My teacher said my presentation needed clearer examples. I revised the presentation. I invented the improvement.", (0,1)),
    ])

# Main Q6: learning from mistakes.
rule(6, "core",
    "Describe a concrete mistake you personally made, such as an incorrect calculation, late task or missing check. Explain the correction and a practical verification or prevention step. Avoid claiming perfection or blaming someone else.",
    [
        ("Owns a specific mistake",
         r"\bI\s+(?:missed|misread|miscalculated|overlooked)\s+(?:the\s+|a\s+|an\s+|my\s+|our\s+)?(?:deadline|calculation|formula|requirement|assignment|submission|reference|data|record|test|test case|instruction|input|step|version|document|file|check|measurement|estimate|budget|answer|report)|\bI\s+(?:submitted|used|entered|copied|made)\s+(?:the\s+|a\s+|an\s+|my\s+|our\s+)?(?:incorrect|wrong|outdated|incomplete|late|duplicate|bad|missing)\s+(?:deadline|calculation|formula|requirement|assignment|submission|reference|data|record|test|instruction|input|step|version|document|file|check|measurement|estimate|budget|answer|report)|\bI\s+submitted\s+(?:the\s+|my\s+|our\s+)?(?:assignment|submission|report|document|work)\s+late\b|\bI\s+(?:forgot to|failed to)\s+(?:check|verify|test|review|record|confirm|submit|include|prepare|share|document)\s+(?:the\s+|a\s+|an\s+|my\s+|our\s+)?(?:deadline|calculation|requirement|assignment|submission|reference|data|record|test|instruction|input|step|version|document|file|measurement|estimate|budget|answer|report)\b",
         r"\b(?:someone else|my teammate|another person)\s+(?:made|caused)\s+(?:all|the entire)\s+(?:of\s+)?(?:mistake|problem|error)\b"),
        ("Explains the specific correction",
         r"\bI\s+(?:corrected|fixed|recalculated|rechecked|revised|updated|replaced|restored|resubmitted|rewrote|changed|tested|reviewed|clarified|added)\s+(?:the\s+|a\s+|an\s+|my\s+|our\s+)?(?:wrong|incorrect|outdated|missing)?\s*(?:calculation|formula|requirement|assignment|submission|reference|data|record|test case|instruction|input|step|version|document|file|check|measurement|estimate|budget|answer|report|schedule|checklist)\b",
         r"\bI\s+(?:left|kept)\s+(?:the\s+)?(?:error|mistake|incorrect value)\s+unchanged\b"),
        ("Verifies correction or adds a concrete prevention measure",
         r"\bI\s+(?:verified|checked|compared|tested|retested|reviewed)\s+(?:the\s+|my\s+|our\s+)?(?:corrected|revised|updated|new|final)\s+(?:result|calculation|data|record|report|assignment|submission|output|schedule|document|file|answer|work)\s+(?:against|with|using)\s+(?:the\s+|a\s+|my\s+|our\s+)?(?:requirements|original source|reference|test|rubric|checklist|expected result|source document|instructions|original data|deadline|sample)\b|\bI\s+(?:added|created|introduced|used|now use|would add)\s+(?:a\s+|an\s+|the\s+|my\s+|our\s+)?(?:checklist|peer review|regression test|validation step|reminder|double-check|test case|review step)\s+(?:to prevent|to catch|to avoid|to reduce)\s+(?:the\s+|a\s+|an\s+)?(?:same mistake|same error|future errors|missed deadlines|late submission|wrong values|missing data|repeat errors|similar mistakes|calculation errors)\b",
         r"\b(?:repeat|use)\s+(?:the\s+)?same\s+(?:mistake|error)\b"),
    ],
    "I misread the requirement. I revised the assignment. I verified the revised assignment against the rubric.",
    "I misread the requirement.",
    "I never make mistakes. Someone else caused the entire problem.",
    [
      ("I misread the requirement, but someone else made the entire mistake. I revised the assignment.", (1,)),
      ("I misread the requirement. I revised the assignment. I added a checklist to prevent the same mistake.", (0,1,2)),
      ("I used the data. I submitted the assignment.", ()),
    ])

# Initial general behavioral questions, matched to their own explicit wording.
# The first two parallel their generic probes: reuse the conservative criteria
# without adding a second independent implementation or looser keyword checks.
for main_index in (0, 1):
    main_key = (ROLE, main_index, "core")
    probe_key = (ROLE, main_index, "partial")
    RULES[main_key] = {
        "outline": RULES[probe_key]["outline"],
        "checks": [dict(check) for check in RULES[probe_key]["checks"]],
    }
    CASES.extend((main_key, answer, expected) for key, answer, expected in tuple(CASES) if key == probe_key)

def as_tuple(check):
    return check["label"], check["pattern"], check.get("reject")

rule(2, "core",
    "Identify a concrete verification step for the prior outcome, then name a feasible improvement you would make next time. Student, personal or volunteer project examples are equally valid.",
    [
        as_tuple(RULES[(ROLE, 2, "partial")]["checks"][0]),
        as_tuple(RULES[(ROLE, 2, "strong")]["checks"][0]),
    ],
    "I checked the completed assignment. Next time I would use a checklist.",
    "I checked the completed assignment.",
    "I felt it was good, and I will just do better.",
    [
        ("I checked the completed assignment, but I guess the results. Next time I would use a checklist.", (1,)),
        ("I would not review the test results. Next time I would not use a checklist.", ()),
    ])

# Natural speech from coursework, personal projects and team tasks. Require
# linked observable actions, rather than inferring a quality or personality.
def _spoken(index,variant,idx,*patterns,reject=""):
    rule=RULES[ROLE,index,variant]["checks"][idx]
    pattern="".join(r"(?=.*\b(?:"+p+r")\b)" for p in patterns)+r".{12,400}"
    rule["pattern"]="(?:"+rule["pattern"]+")|(?:"+pattern+")"
    if reject:rule["reject"]="(?:"+rule.get("reject",r"(?!)")+")|(?:"+reject+")"

_spoken(0,"core",0,r"I (?:cleaned|corrected|revised|prepared|built|edited|tested|wrote|reviewed)",r"responses?|entries|spreadsheet|table|report|dataset|calculation|component")
_spoken(0,"core",1,r"our|my|during|on",r"statistics assignment|class assignment|semester assignment|project team|class project|course project",r"cleaned|corrected|worked|prepared|wrote|assignment|project")
_spoken(1,"core",0,r"could|option|alternative|considered",r"build|create|write|reuse|use|develop",r"\bor\b|instead of|versus",r"component|module|report|template|process|script")
_spoken(1,"core",1,r"reused|selected|chose|used|decided",r"because|since|to save",r"only had (?:\w+\s+){0,3}(?:days?|hours?) left|deadline|limited time|time constraint|cost|effort")
_spoken(2,"core",0,r"ran|executed|tested|checked|verified|compared",r"form tests?|integration tests?|validation check|test cases?|review",r"submission|database|result|output|expected|goal")
_spoken(2,"core",1,r"next time|next attempt|next draft",r"add|create|schedule|update|include|introduce",r"checklist|review step|test|validation|source check|verification step")
_spoken(3,"core",0,r"ask|listen|invite",r"teammate|colleague|team member",r"explain|describe|share",r"blocking them|concerns?|objections?|perspective|problem")
_spoken(3,"core",1,r"compare|evaluate|review|assess",r"both designs|both ideas|both approaches|options|alternatives",r"assignment requirements|shared task requirements|acceptance criteria|objective goal")
_spoken(3,"core",2,r"agree|decide together|settle on",r"try one version|test one approach|trial|next step|action",r"retest|check|test|review together|verify")
_spoken(4,"core",0,r"compare|check|review|assess",r"due dates?|deadlines?|urgency",r"effect of delays|impact of delay|consequences|dependencies|impact")
_spoken(4,"core",1,r"finish|complete|handle|prioritize|work on",r"assignment|task|project|deliverable|commitment",r"first|before",r"because|since|due tonight|due today|deadline")
_spoken(4,"core",2,r"tell|inform|notify|contact|explain",r"teammate|group|teacher|owner|colleague",r"deliver|complete|send|finish",r"tomorrow|another day|new time|revised deadline|later")
_spoken(4,"partial",0,r"confirm|check|verify",r"due dates?|deadlines?|time limit",r"before deciding|before prioritizing|before committing|urgent")
_spoken(4,"strong",0,r"confirmed|earlier|moved|changed",r"deadlines?|due dates?",r"day earlier|hours? earlier|earlier deadline|moved forward")
_spoken(4,"strong",1,r"work on|finish|complete|prioritize",r"assignment|task|work|deliverable",r"first",r"tell|inform|notify|agree",r"teammate|group|teacher|colleague")
_spoken(5,"core",0,r"teacher|mentor|reviewer|peer",r"said|pointed out|showed|explained|gave feedback",r"spreadsheet formulas?|calculation|denominator|report|citation|code|source")
_spoken(5,"core",2,r"asked|request\w*|invited",r"check|review|verify|recheck",r"revised answer|updated report|revised calculation|corrected work|updated result")
_spoken(6,"core",0,r"I forgot|I missed|I omitted|I entered incorrectly|I miscalculated",r"source|citation|reference|number|calculation|requirement")
_spoken(6,"core",1,r"I added|I fixed|I corrected|I recalculated|I replaced",r"missing citation|missing source|incorrect entry|wrong calculation|missing reference|error")
_spoken(6,"core",2,r"made|created|introduced|used|added",r"source checklist|reference checklist|verification checklist|review checklist|validation check",r"next draft|next time|future task|before submission")
_spoken(2,"strong",0,r"next time|next attempt",r"add|include|create|introduce",r"review each receipt|receipt review|review step|checklist|validation step|source check")
_spoken(2,"strong",1,r"because|since|to avoid",r"spent|wasted|lost|delay|previously|previous",r"duplicated costs|duplicate entries|rework|calculation errors?|missed requirements?")
_spoken(3,"partial",1,r"agree on|clarify|identify|confirm",r"assignment.s shared goal|shared assignment goal|shared task goal|common task goal|shared project objective")
