"""Versioned, conservative Software Engineer extended-interview checks.

Each criterion recognizes an affirmative, scenario-specific claim. Exact
transcript evidence is extracted by the shared evaluator. These are limited
reference checks, not a semantic grading or hiring model.

Keys refer to the original role core index, before scenario rotation.
"""
ROLE = "software-engineering"
RULES = {}
CASES = []


def rule(index, variant, outline, checks, correct, partial, incorrect, adversarial=()):
    key = (ROLE, index, variant)
    assert key not in RULES
    RULES[key] = {
        "outline": outline,
        "checks": [
            {"label": label, "pattern": pattern, **({"reject": reject} if reject else {})}
            for label, pattern, reject in checks
        ],
    }
    CASES.extend([
        (key, correct, tuple(range(len(checks)))),
        (key, partial, (0,)),
        (key, incorrect, ()),
        *[(key, text, tuple(expected)) for text, expected in adversarial],
    ])


rule(0, "partial",
    "Return an explicit validation failure to the caller. Explain that negative seat quantities are invalid and give a usable reason rather than a successful reservation.",
    [
        ("Returns an explicit validation failure",
         r"\b(?:return|raise|respond with|send|report)\s+(?:an?\s+|the\s+)?(?:validation error|invalid input error|bad request|failure response|http\s+(?:400|422)|(?:400|422)\s+(?:bad request|status|response|error)|valueerror)\b",
         r"\b(?:return|respond with|send|report)\s+(?:a\s+)?(?:success(?:ful)?(?:\s+response)?|200\s*ok|http\s*200)\b"),
        ("Explains why the requested quantity is invalid",
         r"\b(?:explain|indicate|tell the caller|state|show|report)\s+(?:that\s+)?(?:the\s+)?(?:requested\s+)?(?:seat\s+)?(?:quantity|count|amount|request)(?:\s+(?:of|is))?\s+(?:must be positive|must be greater than zero|cannot be negative|is invalid|is negative|negative two|is below zero)\b|\b(?:explain|indicate|state|report)\s+(?:that\s+)?(?:a\s+)?negative\s+(?:seat\s+)?(?:quantity|reservation|request)\s+(?:is invalid|is rejected|cannot be accepted)\b",
         r"\b(?:accept|allow|approve|permit)\s+(?:a\s+)?negative\s+(?:seat\s+)?(?:quantity|reservation|request)\b"),
    ],
    "Return a validation error. Explain that the seat quantity must be positive.",
    "Return a validation error.",
    "Return success and silently adjust available seats.",
    [
      ("Return a validation error, but return HTTP 200. Explain that the seat quantity must be positive.", (1,)),
      ("Do not return a validation error. Approve a negative reservation.", ()),
    ])

rule(0, "strong",
    "Arrange a known inventory count, invoke the reservation with a negative quantity, verify rejection, and assert the inventory after the rejected request equals its original count.",
    [
        ("Exercises a rejected negative reservation",
         r"\b(?:call|invoke|submit|attempt|send|request|test)\s+(?:the\s+|a\s+|an\s+)?(?:reservation\s+)?(?:with|for)?\s*(?:a\s+)?(?:negative(?:\s+two)?|minus\s+two|-\s*2)\s*(?:seats?|seat quantity|reservation|request|quantity|input|value)\b|\b(?:test|submit|invoke)\s+(?:an?\s+)?(?:invalid|negative)\s+(?:reservation|seat quantity|request)\b",
         r"\b(?:accept|allow|approve|permit)\s+(?:a\s+)?negative\s+(?:seat\s+)?(?:quantity|reservation|request)\b"),
        ("Checks the inventory invariant before and after rejection",
         r"\b(?:assert|verify|check|compare|confirm)\s+(?:that\s+)?(?:the\s+)?(?:inventory|available seats?|seat count|capacity)\s+(?:after\s+(?:the\s+)?(?:rejection|request|error|failed reservation)\s+)?(?:equals?|matches?|is the same as|remains?\s+equal to)\s+(?:the\s+)?(?:original|initial|previous|before|starting)\s*(?:inventory|count|value|capacity|state)?\b|\b(?:assert|verify|check|confirm)\s+(?:that\s+)?(?:the\s+)?(?:inventory|available seats?|seat count|capacity)\s+(?:remains?|stays?|is)\s+unchanged\b",
         r"\b(?:change|increase|decrease|decrement|increment|mutate|update)\s+(?:the\s+)?(?:inventory|seat count|capacity)\s+after\s+(?:a\s+|the\s+)?(?:rejection|failed reservation|error)\b"),
    ],
    "Submit a negative reservation. Assert that the seat count after rejection equals the original count.",
    "Submit a negative reservation.",
    "Test only valid bookings and update the inventory after rejection.",
    [
      ("Do not submit a negative reservation. Assert that inventory remains unchanged.", (1,)),
      ("Submit a negative reservation. Assert that inventory remains unchanged, then increase the inventory after rejection.", (0,)),
    ])

rule(1, "partial",
    "Test the exact inclusive boundary (score 80), and assert that this candidate is eligible.",
    [
        ("Tests a score at the exact boundary",
         r"\b(?:test|run|check|exercise|try|use)\s+(?:a\s+|the\s+)?(?:boundary\s+)?(?:test\s+)?(?:with\s+|at\s+|for\s+)?(?:the\s+)?(?:score|input|value)\s+(?:of\s+)?(?:exactly\s+)?80\b",
         None),
        ("Expects acceptance at score 80",
         r"\b(?:assert|expect|verify|check|confirm)\s+(?:that\s+)?(?:the\s+)?(?:applicant|candidate|score|input)?\s*(?:with\s+|at\s+|of\s+)?80\s+(?:should\s+|must\s+|will\s+)?(?:be\s+)?(?:eligible|accepted|qualified|qualifies|passes|pass|true|is eligible|is accepted|is qualified)\b|\b(?:assert|expect|verify|check)\s+80\s+is\s+(?:eligible|accepted|qualified|true)\b",
         r"\b(?:score\s+(?:of\s+)?|at\s+)?80\s+(?:(?:should|must|will|is)\s+)?(?:be\s+)?(?:rejected|ineligible|ineligible|not eligible|not accepted|not qualify|fails)\b"),
    ],
    "Test a score of 80. Assert that score 80 is eligible.",
    "Test a score of 80.",
    "Test a score of 81; the score 80 is rejected.",
    [
      ("Test a score of 80. Assert that score 80 is eligible. Score 80 should be rejected.", (0,)),
      ("Do not test a score of 80.", ()),
    ])

rule(1, "strong",
    "Write an eligibility test at exactly 80 that expects true, run it against the current strict greater-than implementation, and confirm the test fails before changing the comparison.",
    [
        ("Creates the failing inclusive-boundary assertion",
         r"\b(?:assert|expect|verify|check)\s+(?:that\s+)?(?:the\s+)?(?:applicant|candidate|score|input)?\s*(?:with\s+|at\s+|of\s+)?80\s+(?:should\s+|must\s+|will\s+)?(?:be\s+)?(?:is eligible|is accepted|is qualified|eligible|accepted|qualified|qualifies|passes|pass|true)\b",
         r"\b(?:score\s+(?:of\s+)?|at\s+)?80\s+(?:(?:should|must|will|is)\s+)?(?:be\s+)?(?:rejected|ineligible|not eligible|not accepted|not qualify|fails)\b"),
        ("Reproduces the regression before the fix",
         r"\b(?:run|execute)\s+(?:the\s+|this\s+|a\s+)?(?:regression|boundary|eligibility|failing)?\s*test\s+(?:against\s+(?:the\s+)?(?:current|old|broken|existing)\s+(?:code|implementation|comparison)|before\s+(?:the\s+)?(?:fix|change|patch|changing|fixing))\b.{0,70}\b(?:expect|confirm|observe|see|verify|check)\s+(?:that\s+)?(?:it\s+|the test\s+)?(?:fails|fail|failure)\b|\b(?:confirm|observe|verify|see)\s+(?:the\s+|that\s+)?(?:test\s+)?(?:fails|failure|failing test)\s+(?:on\s+(?:the\s+)?(?:old|broken|current)\s+(?:code|implementation)|before\s+(?:the\s+)?fix)\b",
         r"\b(?:skip|avoid|omit)\s+(?:the\s+)?(?:failing|regression|boundary)?\s*test\s+before\s+(?:the\s+)?(?:fix|patch)\b"),
    ],
    "Assert that score 80 is eligible. Run the boundary test against the broken implementation and confirm it fails.",
    "Assert that score 80 is eligible.",
    "Patch the comparison immediately; test only 81 afterward.",
    [
      ("Assert that score 80 is eligible. Score 80 should be rejected.", ()),
      ("Assert that score 80 is eligible. Do not run the boundary test against the broken implementation and confirm it fails.", (0,)),
    ])

rule(2, "partial",
    "Choose a previously known-good commit where the same test passed, check it out, and rerun the test in the corresponding environment to establish that it is genuinely passing.",
    [
        ("Selects a known-good historical commit",
         r"\b(?:choose|select|identify|pick|find|locate|use)\s+(?:the\s+|a\s+)?(?:last\s+|previous(?:ly)?\s+|an?\s+)?(?:known[\s-]good|passing|working|successful)\s+(?:commit|revision|version|release)\b|\b(?:choose|select|identify|pick|find|locate)\s+(?:the\s+|a\s+)?(?:commit|revision|version|release)\s+(?:where|when|that)\s+(?:the\s+)?(?:test|build|suite)\s+(?:had\s+)?passed\b",
         r"\b(?:choose|select|pick|use)\s+(?:a\s+|the\s+)?(?:random|unverified|failing|known[\s-]bad)\s+(?:commit|revision|version)\b"),
        ("Reruns the same test at that revision",
         r"\b(?:check\s*out|checkout|switch to|restore)\s+(?:the\s+|a\s+|that\s+)?(?:historical|known[\s-]good|passing|previous)?\s*(?:commit|revision|version)\b.{0,70}\b(?:run|rerun|execute)\s+(?:the\s+)?(?:same|original|regression)\s+test\b|\b(?:run|rerun|execute)\s+(?:the\s+)?(?:same|original|regression)\s+test\s+(?:at|on|against)\s+(?:the\s+|a\s+|that\s+)?(?:known[\s-]good|passing|previous|historical)?\s*(?:commit|revision|version)\b",
         r"\b(?:skip|avoid|omit)\s+(?:rerunning|running|executing)\s+(?:the\s+)?(?:same|original|regression)\s+test\b"),
    ],
    "Identify a known-good commit. Check out that revision and rerun the same test.",
    "Identify a known-good commit.",
    "Choose a random commit and assume it passed.",
    [
       ("Identify a known-good commit, but choose a random commit. Rerun the same test on that revision.", (1,)),
       ("The known good commit, revision, test, version, passing.", ()),
    ])

rule(2, "strong",
    "Reproduce the failure on the first bad commit and success on its parent using the same test and environment. Inspect or isolate the relevant change, then revert or fix it and rerun the test to confirm causality.",
    [
        ("Checks the failing commit against its passing parent",
         r"\b(?:run|rerun|execute|compare)\s+(?:the\s+)?(?:same|original|regression)\s+test\s+(?:on|at|against)\s+(?:the\s+)?(?:identified|first bad|suspect|failing|bad)\s+commit\b.{0,80}\b(?:parent|previous|preceding)\s+(?:commit|revision)\b|\b(?:reproduce|confirm|verify)\s+(?:the\s+)?failure\s+(?:on|at)\s+(?:the\s+)?(?:identified|first bad|suspect|failing|bad)\s+commit\b.{0,80}\b(?:pass|passes|passing|works|success)\b.{0,35}\b(?:parent|previous|preceding)\s+(?:commit|revision)\b",
         r"\b(?:skip|ignore)\s+(?:the\s+)?(?:parent|previous|preceding)\s+(?:commit|revision)\b"),
        ("Isolates the suspected change and reruns the test",
         r"\b(?:revert|undo|isolate|fix|remove)\s+(?:only\s+|the\s+)?(?:suspected|relevant|offending|specific|identified)?\s*(?:change|diff|patch|commit)\b.{0,70}\b(?:rerun|run|execute)\s+(?:the\s+)?(?:same|original|regression)\s+test\b",
         r"\b(?:revert|undo|remove)\s+(?:all|every)\s+(?:changes|commits)\b"),
    ],
    "Run the same test on the first bad commit and its parent commit. Revert the suspected change and rerun the regression test.",
    "Run the same test on the first bad commit and its parent commit.",
    "Assume the latest commit caused it and revert all changes.",
    [
       ("Run the same test on the first bad commit and its parent commit, but skip the parent commit.", ()),
       ("Revert the suspected change and rerun the regression test, then revert all commits.", ()),
    ])

rule(3, "core",
    "Reproduce the failing request with a concrete input. Trace the producer/consumer API boundary and compare the changed status, payload, schema, or contract with what the dependent feature expects. Add a focused regression or contract test for the smallest compatible fix.",
    [
        ("Reproduces the failing request with its inputs",
         r"\b(?:reproduce|replay|repeat|send|rerun)\s+(?:the\s+|a\s+)?(?:original|failing|broken)\s+(?:api\s+)?request\s+(?:using|with|for)\s+(?:the\s+|a\s+)?(?:same\s+|original\s+|known\s+|specific\s+)?(?:input|inputs|payload|parameters|request body|test data)\b",
         r"\b(?:skip|avoid|omit)\s+(?:reproducing|replaying|rerunning)\s+(?:the\s+)?(?:failing|original)\s+request\b"),
        ("Checks actual API behavior against the expected contract",
         r"\b(?:compare|check|inspect|match)\s+(?:the\s+)?(?:actual|new|changed|returned)\s+(?:response|status(?:\s+code)?|payload|schema|fields?)\s+(?:against|with|to)\s+(?:the\s+)?(?:expected|documented|previous|old)\s+(?:contract|response|schema|status(?:\s+code)?|payload|fields?)\b|\b(?:compare|check)\s+(?:the\s+)?(?:producer|server|api)\s+(?:response|schema|payload)\s+(?:against|with)\s+(?:what\s+)?(?:the\s+)?(?:consumer|client|dependent feature)\s+(?:expects|expectation|contract)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:api\s+)?contract\b"),
        ("Verifies a focused regression or compatibility test",
         r"\b(?:add|write|run|rerun|execute)\s+(?:a\s+|the\s+)?(?:focused\s+)?(?:regression|contract|integration|compatibility)\s+test\s+(?:for|on|against|covering|of)\s+(?:the\s+)?(?:broken|failing|dependent|changed|original)?\s*(?:request|feature|api|endpoint|contract|response)\b",
         r"\b(?:skip|omit|avoid)\s+(?:the\s+)?(?:regression|contract|integration|compatibility)\s+test\b"),
    ],
    "Reproduce the failing request with the same input. Compare the actual response against the expected contract. Add a regression test for the broken request.",
    "Reproduce the failing request with the same input.",
    "Rewrite the entire application and ignore the API contract.",
    [
       ("Reproduce the failing request with the same input. Compare the actual response against the expected contract. Ignore the API contract.", (0,)),
       ("Do not reproduce the failing request with the same input. Skip the regression test.", ()),
    ])

rule(3, "partial",
    "Begin by capturing a reproducible failing request and its input. Read its returned status and response payload or trace the request through correlated logs to isolate the changed boundary.",
    [
        ("Replays the original failing input",
         r"\b(?:reproduce|replay|repeat|send|rerun)\s+(?:the\s+|a\s+)?(?:original|failing|broken)\s+(?:api\s+)?request\s+(?:using|with|for)\s+(?:the\s+|a\s+)?(?:same\s+|original\s+|known\s+|specific\s+)?(?:input|inputs|payload|parameters|request body|test data)\b",
         r"\b(?:skip|avoid|omit)\s+(?:reproducing|replaying|rerunning)\s+(?:the\s+)?(?:failing|original)\s+request\b"),
        ("Inspects the failing response or trace",
         r"\b(?:inspect|record|capture|check|read|log)\s+(?:the\s+)?(?:returned|actual|failing|new|changed)\s+(?:http\s+)?(?:status(?:\s+code)?|response(?:\s+body)?|payload|error response)\b|\b(?:trace|follow)\s+(?:the\s+)?(?:failing|original)\s+request\s+(?:through|using|with)\s+(?:the\s+)?(?:correlated\s+|request\s+|server\s+)?(?:logs|traces|trace id|request id)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:response|status code|request logs)\b"),
    ],
    "Replay the failing request with the original payload. Inspect the returned status code.",
    "Replay the failing request with the original payload.",
    "Restart everything without inspecting the error.",
    [
      ("Replay the failing request with the original payload. Do not inspect the returned status code.", (0,)),
      ("I will skip reproducing the failing request. Trace the failing request using correlated logs.", (1,)),
    ])

rule(3, "strong",
    "Create a regression test with the original failing input, verify the dependent feature now completes correctly, and verify existing clients still receive the expected compatible output.",
    [
        ("Tests the exact failing input",
         r"\b(?:add|write|run|rerun|execute)\s+(?:a\s+|the\s+)?(?:focused\s+)?(?:regression|contract|integration)\s+test\s+(?:using|with|for|covering)\s+(?:the\s+)?(?:original(?:\s+(?:failing|broken))?|failing|broken)\s+(?:request|input|payload|parameters|api call)\b",
         r"\b(?:skip|avoid|omit)\s+(?:the\s+)?(?:regression|contract|integration)\s+test\b"),
        ("Verifies dependent feature behavior",
         r"\b(?:assert|verify|check|confirm)\s+(?:that\s+)?(?:the\s+)?(?:dependent|downstream|affected)\s+feature\s+(?:now\s+|still\s+)?(?:works|succeeds|passes|completes\s+correctly|returns\s+the\s+expected\s+result)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:dependent|downstream|affected)\s+feature\b"),
        ("Checks backward compatibility",
         r"\b(?:assert|verify|check|confirm|test)\s+(?:that\s+)?(?:the\s+)?(?:existing|other|older)\s+(?:clients|consumers|requests)\s+(?:still\s+|continue to\s+)?(?:receive|return|get|use)\s+(?:the\s+|a\s+)?(?:expected|compatible|unchanged|original)\s+(?:response|schema|payload|contract|output)\b",
         r"\b(?:break|ignore)\s+(?:the\s+)?(?:existing|older)\s+(?:clients|consumers|contract)\b"),
    ],
    "Write a regression test with the original failing request. Verify that the dependent feature works. Confirm existing clients still receive the expected response.",
    "Write a regression test with the original failing request.",
    "Use a screenshot of the landing page and ignore the dependent feature.",
    [
      ("Write a regression test with the original failing request. Verify that the dependent feature works, but ignore the dependent feature.", (0,)),
      ("Do not write a regression test with the original failing request.", ()),
    ])

rule(4, "core",
    "Confirm both designs satisfy the same correctness requirements and constraints. Measure representative workload and compare latency, throughput or resource cost on the same conditions. Include maintainability and complexity in the trade-off rather than choosing by preference alone.",
    [
        ("Compares correctness against shared requirements",
         r"\b(?:verify|check|test|compare|confirm|evaluate)\s+(?:that\s+)?(?:both|the two)\s+(?:designs|solutions|approaches|implementations)\s+(?:meet|satisfy|fulfill|pass|support|against)\s+(?:the\s+)?(?:same|common|required|acceptance|functional)\s+(?:requirements|constraints|tests|behavior|criteria)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:correctness|requirements|constraints)\b"),
        ("Compares measured real-workload performance",
         r"\b(?:measure|benchmark|compare|test)\s+(?:the\s+)?(?:latency|throughput|memory(?:\s+usage)?|resource(?:\s+cost)?|response time|performance)\s+(?:for\s+both\s+designs\s+)?(?:on|under|with|using)\s+(?:the\s+|a\s+)?(?:same|representative|realistic|identical)\s+(?:workload|traffic|data|conditions|benchmark)\b",
         r"\b(?:guess|assume)\s+(?:the\s+)?(?:latency|throughput|performance)\b"),
        ("Considers the cost of maintenance and complexity",
         r"\b(?:compare|assess|evaluate|weigh|consider)\s+(?:the\s+)?(?:maintenance|maintainability|complexity|operational cost|implementation cost|support effort)\s+(?:of\s+both\s+designs|against|versus|and|relative to)\s*(?:the\s+)?(?:performance|complexity|maintainability|maintenance|benefits|cost|latency)?\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:maintenance|maintainability|complexity)\b"),
    ],
    "Verify both designs meet the same requirements. Measure latency under the same workload. Weigh maintainability against performance.",
    "Verify both designs meet the same requirements.",
    "Pick whichever seems cool and assume performance.",
    [
      ("Verify both designs meet the same requirements but ignore correctness. Measure latency under the same workload.", (1,)),
      ("Correctness complexity maintainability latency throughput benchmark.", ()),
    ])

rule(4, "partial",
    "Identify a consequential assumption such as expected request volume, data size, latency target, or required behavior. Confirm that assumption with actual traffic/requirements evidence or a representative measured scenario before choosing.",
    [
        ("Identifies a specific workload or correctness assumption",
         r"\b(?:check|identify|clarify|question|confirm|validate)\s+(?:the\s+)?(?:expected|assumed|target|required|peak|average)?\s*(?:request volume|traffic volume|data size|workload|latency target|latency requirement|throughput target|user requirement|functional requirement|correctness constraint)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:workload|requirements|traffic volume|data size|latency target)\b"),
        ("Verifies the assumption against evidence or a representative test",
         r"\b(?:validate|verify|confirm|check|compare)\s+(?:the\s+|that\s+)?(?:assumption|estimate|target|expected workload)\s+(?:using|against|with|from)\s+(?:the\s+)?(?:actual|observed|documented|measured|representative|realistic)\s+(?:traffic|logs|metrics|requirements|workload|benchmark|data)\b",
         r"\b(?:guess|assume)\s+(?:the\s+)?(?:workload|traffic|performance)\b"),
    ],
    "Check the expected request volume. Validate that assumption against actual traffic.",
    "Check the expected request volume.",
    "Assume the workload and choose before measuring.",
    [
      ("Check the expected request volume. Validate that assumption against actual traffic, then guess the workload.", (0,)),
      ("Do not check the expected request volume.", ()),
    ])

rule(4, "strong",
    "A clear decision criterion changes the choice: for example prefer the simpler maintainable design if it meets the measured latency target; accept complexity only when measured performance or resource constraints justify the cost.",
    [
        ("States a measurable decision threshold",
         r"\b(?:switch|choose|prefer|change|select)\s+(?:to\s+|the\s+)?(?:the\s+)?(?:other|faster|simpler|more complex|alternative|second|first)\s+(?:design|solution|approach)\s+(?:if|when|only if|whenever)\s+(?:the\s+)?(?:measured\s+)?(?:latency|throughput|memory|response time|resource cost|performance)\s+(?:exceeds|falls below|misses|fails|meets|cannot meet|violates)\s+(?:the\s+|a\s+|our\s+)?(?:target|limit|budget|requirement|threshold|slo)\b",
         r"\b(?:switch|change|choose)\s+(?:the\s+)?design\s+(?:randomly|without\s+measurement)\b"),
        ("Weighs maintenance or complexity against the measured benefit",
         r"\b(?:weigh|compare|justify|balance|accept)\s+(?:the\s+)?(?:added\s+|extra\s+|higher\s+)?(?:complexity|maintenance cost|operational cost|support effort)\s+(?:against|versus|by|only for|for)\s+(?:the\s+|a\s+)?(?:measured\s+|significant\s+)?(?:latency improvement|performance gain|throughput improvement|resource savings|performance benefit)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:complexity|maintenance cost|operational cost)\b"),
    ],
    "Switch to the other design if measured latency exceeds the target. Weigh added complexity against the measured performance gain.",
    "Switch to the other design if measured latency exceeds the target.",
    "Choose based purely on personal preference.",
    [
      ("Switch to the other design if measured latency exceeds the target but change the design without measurement.", ()),
      ("Do not switch to the other design if measured latency exceeds the target.", ()),
    ])

rule(5, "core",
    "Split the proposed change into small, focused, independently reviewable pieces. Provide the rationale, scope, constraints or trade-offs, and focused tests showing the changed behavior before asking for review.",
    [
        ("Splits the change into smaller reviewable pieces",
         r"\b(?:split|break|divide|separate)\s+(?:the\s+)?(?:change|pull request|pr|patch|work)\s+into\s+(?:smaller|small|focused|independent|independently reviewable)\s+(?:commits|pull requests|prs|patches|parts|changes|units)\b",
         r"\b(?:combine|merge|squash)\s+(?:all|every)\s+(?:changes|features|responsibilities)\s+into\s+(?:one|a single)\s+(?:pr|pull request|commit)\b"),
        ("Documents decision rationale or trade-offs",
         r"\b(?:explain|document|describe|state|summarize)\s+(?:the\s+)?(?:design|implementation|technical|change)?\s*(?:rationale|trade[\s-]?offs?|why the change|reason for the change|decision|scope)\b",
         r"\b(?:hide|omit|ignore)\s+(?:the\s+)?(?:rationale|trade[\s-]?offs?|reason|scope)\b"),
        ("Provides focused tests for the changed behavior",
         r"\b(?:add|write|provide|run|include)\s+(?:a\s+|the\s+)?(?:focused|targeted|unit|regression|integration)\s+tests?\s+(?:for|covering|that verify|to verify)\s+(?:the\s+)?(?:changed|new|modified|affected|expected)\s+(?:behavior|feature|code|logic|functionality|path)\b",
         r"\b(?:skip|omit|avoid)\s+(?:the\s+)?(?:focused|unit|regression|integration)?\s*tests?\b"),
    ],
    "Split the change into smaller commits. Explain the design rationale. Add focused tests for the changed behavior.",
    "Split the change into smaller commits.",
    "Merge all changes into one pull request and skip tests.",
    [
      ("Split the change into smaller commits, then combine all changes into one commit. Explain the design rationale.", (1,)),
      ("Do not split the change into smaller commits. Hide the rationale.", ()),
    ])

rule(6, "core",
    "Monitor a meaningful product or operational signal such as error rate or latency, introduce the release through a limited rollout, and define an alert or rollback condition tied to a measurable threshold.",
    [
        ("Tracks a meaningful operational signal",
         r"\b(?:monitor|track|measure|watch|record)\s+(?:the\s+)?(?:feature\s+|service\s+|request\s+|production\s+)?(?:error rate|failure rate|p(?:95|99)\s+latency|response time|latency|request success rate|availability|crash rate)\b",
         r"\b(?:ignore|skip)\s+(?:the\s+)?(?:error rate|failure rate|latency|metrics)\b"),
        ("Uses a controlled rollout",
         r"\b(?:release|deploy|roll out|introduce|enable)\s+(?:the\s+)?(?:new\s+)?(?:feature|change|release|version)\s+(?:gradually|via\s+(?:a\s+)?canary|through\s+(?:a\s+)?canary|to\s+(?:a\s+)?(?:small|limited|test)\s+(?:group|cohort|percentage|subset)(?:\s+of\s+users)?|behind\s+(?:a\s+)?feature flag)\b|\b(?:use|start with)\s+(?:a\s+)?(?:canary rollout|staged rollout|gradual rollout|limited rollout|feature flag)\b",
         r"\b(?:release|deploy|roll out|enable)\s+(?:the\s+)?(?:feature|change|release)\s+(?:to everyone immediately|to all users immediately|at once)\b"),
        ("Defines a measurable rollback or alert threshold",
         r"\b(?:rollback|roll back|revert|disable\s+(?:the\s+)?feature|alert|pause\s+(?:the\s+)?rollout)\s+(?:if|when|once)\s+(?:the\s+)?(?:error rate|failure rate|latency|p(?:95|99)\s+latency|response time|crash rate)\s+(?:exceeds|crosses|rises above|passes|reaches|is above)\s+(?:the\s+|a\s+|our\s+)?(?:threshold|limit|budget|target|slo|\d+(?:\.\d+)?\s*(?:%|percent|ms|seconds?|milliseconds?))\b",
         r"\b(?:never|do not|don't)\s+(?:rollback|roll back|revert|disable\s+(?:the\s+)?feature|alert)\b"),
    ],
    "Monitor the error rate. Use a canary rollout. Roll back if error rate exceeds the threshold.",
    "Monitor the error rate.",
    "Release the feature to everyone immediately and ignore metrics.",
    [
      ("Monitor the error rate but ignore the error rate. Use a canary rollout. Roll back if error rate exceeds the threshold.", (1,2)),
      ("Do not monitor the error rate. Never roll back.", ()),
    ])

# Common spoken constructions uncovered by external natural-answer fixtures.
def _spoken(index, variant, check, pattern):
    item=RULES[(ROLE,index,variant)]["checks"][check]
    item["pattern"]=r"(?:"+item["pattern"]+r")|(?:"+pattern+r")"

_spoken(0,"partial",0,r"\b(?:return|respond with|send|raise)\s+(?:an?\s+)?(?:400|422)\s+validation error\b")
_spoken(0,"strong",0,r"\b(?:call|invoke|test|submit)\s+(?:the\s+)?(?:reserve|reservation)(?:\s+operation)?\s+with\s+(?:a\s+)?quantity\s+of\s+(?:minus\s+two|negative\s+two|-2)\b.{0,45}\b(?:rejects?|fails?|error)\b")
_spoken(0,"strong",1,r"\b(?:compare|check|verify)\s+(?:the\s+)?(?:available\s+)?(?:seat count|inventory|capacity)\s+before\s+and\s+after\b.{0,60}\b(?:assert|verify|confirm)\s+(?:that\s+)?(?:they(?:'re| are)|both (?:are|remain))\s+equal\b")
_spoken(1,"strong",0,r"\b(?:write|add|create)\s+(?:a\s+)?(?:boundary|eligibility|regression)?\s*test\s+(?:at|with|for)\s+(?:score\s+)?80\b.{0,55}\b(?:asserting|assert|expecting|expect)\s+(?:that\s+)?(?:the\s+)?(?:student|candidate|applicant|score)\s+(?:is|should be|will be)\s+(?:eligible|accepted|qualified)\b")
_spoken(1,"strong",1,r"\b(?:run|execute)\s+(?:that|the|this)\s+test\s+on\s+(?:the\s+)?(?:broken|old|current)\s+version\b.{0,60}\b(?:confirm|verify|check|observe)\s+(?:that\s+)?it\s+fails\b")
_spoken(2,"strong",0,r"\b(?:run|rerun|execute)\s+(?:the\s+)?(?:same|original|regression)\s+test\s+on\s+(?:the\s+)?(?:suspect|identified|failing|bad)\s+commit\s+and\s+(?:its|the)\s+parent\b.{0,45}\b(?:pass|passes|passing)\b")
_spoken(2,"strong",1,r"\b(?:revert|undo|isolate|remove)\s+(?:just\s+|only\s+)?(?:the\s+)?(?:suspected|offending|specific|relevant)\s+(?:change|diff|patch)\b.{0,50}\b(?:run|rerun|execute)\s+(?:the\s+)?test\s+again\b")


# Explicit invariant language is affirmative despite the word cannot.
RULES[(ROLE,0,"partial")]["checks"][1]["allow_negation"]=r"\b(?:requested\s+)?(?:seat\s+)?quantity cannot be negative\b"
