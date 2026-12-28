"""Extended Data Analyst reference claims and reviewed synthetic expectations.

Key: role, original core topic index, core/partial/strong. These checks
recognize explicit supported claims; they do not establish semantic mastery.
"""
ROLE = "data-analyst"

# Tests are data, not candidate records. Each prompt has a full, partial and
# unrelated or false response; extra cases show contradictory assertions.
CASES = [
((ROLE, 0, "partial"), "Count all completed sessions even when a score is missing. COUNT(score) excludes null values.", [0, 1]),
((ROLE, 0, "partial"), "COUNT(score) excludes null values.", [1]),
((ROLE, 0, "partial"), "COUNT(score) includes null values. Scores and sessions are always equal.", []),
((ROLE, 0, "strong"), "Create a sample containing scores of zero and NULL. Run COUNT(*) and COUNT(score) and compare the results with the expected totals.", [0, 1]),
((ROLE, 0, "strong"), "Create a sample containing scores of zero and NULL.", [0]),
((ROLE, 0, "strong"), "I would use a random visualization and assume it is correct.", []),
((ROLE, 1, "partial"), "The candidate remains in the joined result. The interview ID is NULL.", [0, 1]),
((ROLE, 1, "partial"), "The interview ID is NULL.", [1]),
((ROLE, 1, "partial"), "An inner join removes the candidate. The interview ID is zero.", []),
((ROLE, 1, "strong"), "Create a test candidate without interviews and another with interviews. Use COUNT(interview.id) and assert that the unmatched candidate returns zero.", [0, 1]),
((ROLE, 1, "strong"), "Create a test candidate without interviews and another with interviews.", [0]),
((ROLE, 1, "strong"), "Use COUNT(*) and assign one interview to every candidate.", []),
((ROLE, 2, "partial"), "Investigate why the scores are missing, for instance a pending assessment or data error. Compare missingness rates across candidate groups.", [0, 1]),
((ROLE, 2, "partial"), "Investigate why the scores are missing.", [0]),
((ROLE, 2, "partial"), "Fill all missing scores with zero automatically.", []),
((ROLE, 2, "strong"), "Calculate the mean using observed scores and another plausible imputation. Report both means and their denominators to show sensitivity.", [0, 1]),
((ROLE, 2, "strong"), "Calculate the mean using observed scores and another plausible imputation.", [0]),
((ROLE, 2, "strong"), "Use zero for every incomplete row and hide the effect.", []),
((ROLE, 3, "core"), "Align the KPI definitions and aggregation rules. Match the filters and date ranges. Trace conflicting records back to the source data.", [0, 1, 2]),
((ROLE, 3, "core"), "Align the KPI definitions and aggregation rules.", [0]),
((ROLE, 3, "core"), "Average the conflicting KPIs without checking anything.", []),
((ROLE, 3, "partial"), "Compare the KPI definitions and denominator. Match the filters and time windows before comparing values.", [0, 1]),
((ROLE, 3, "partial"), "Compare the KPI definitions and denominator.", [0]),
((ROLE, 3, "partial"), "Choose the larger number because it looks better.", []),
((ROLE, 3, "strong"), "Recalculate both reports using the same source records and filters. Assert that the KPI totals agree and investigate any remaining difference.", [0, 1]),
((ROLE, 3, "strong"), "Recalculate both reports using the same source records and filters.", [0]),
((ROLE, 3, "strong"), "I would delete the smaller report.", []),
((ROLE, 4, "core"), "Review the exclusion rule and how many rows were removed. Compare the included and excluded groups for selection bias. Recompute the metric with and without those records.", [0, 1, 2]),
((ROLE, 4, "core"), "Review the exclusion rule and how many rows were removed.", [0]),
((ROLE, 4, "core"), "Exclude all bad-looking values because a higher KPI is always correct.", []),
((ROLE, 4, "partial"), "Check whether missing scores depend on the candidate group. Compare included and excluded records to assess representativeness.", [0, 1]),
((ROLE, 4, "partial"), "Check whether missing scores depend on the candidate group.", [0]),
((ROLE, 4, "partial"), "Assume all missing records are random without checking.", []),
((ROLE, 4, "strong"), "If excluding incomplete rows creates selection bias, use another documented missing-data approach. Compare the metric under both approaches and disclose the uncertainty.", [0, 1]),
((ROLE, 4, "strong"), "If excluding incomplete rows creates selection bias, use another documented missing-data approach.", [0]),
((ROLE, 4, "strong"), "Choose the approach with the highest metric and hide missing records.", []),
((ROLE, 5, "core"), "Describe the change in plain language with the baseline and magnitude. Explain uncertainty and distinguish correlation from causation. Recommend collecting more evidence before changing policy.", [0, 1, 2]),
((ROLE, 5, "core"), "Describe the change in plain language with the baseline and magnitude.", [0]),
((ROLE, 5, "core"), "Claim correlation proves causation and invent the result.", []),
((ROLE, 6, "core"), "Save the versioned source data snapshot and parameters. Version-control transformation scripts and document assumptions. Run validation tests for expected row counts before publishing.", [0, 1, 2]),
((ROLE, 6, "core"), "Save the versioned source data snapshot and parameters.", [0]),
((ROLE, 6, "core"), "Make undocumented edits to the spreadsheet and overwrite the original.", []),
# Independent adversarial examples: contradictions, negation and isolated jargon.
((ROLE, 0, "partial"), "COUNT(score) excludes null values. COUNT(score) includes null values.", []),
((ROLE, 1, "partial"), "The candidate remains in the joined result. The candidate is dropped from the join. The interview ID is NULL.", [1]),
((ROLE, 2, "partial"), "I would not investigate why the scores are missing.", []),
((ROLE, 3, "core"), "Do not align the KPI definitions. filters time period sources", []),
((ROLE, 4, "strong"), "Selection bias, alternative, compare, uncertainty.", []),
((ROLE, 6, "core"), "Versioned, data, snapshot, scripts, validation.", []),
]

def c(label, pattern, reject=None):
    result = {"label": label, "pattern": pattern}
    if reject:
        result["reject"] = reject
    return result

def rule(outline, *checks):
    return {"outline": outline, "checks": list(checks)}

RULES = {
    (ROLE, 0, "partial"): rule(
        "Count all completed sessions, including rows with unscored interviews. A count of the nullable score column excludes NULL but includes a score of zero.",
        c("Includes unscored sessions in session count",
          r"\bcount(?:s|ing)?\s+(?:all|every|each)\s+(?:completed\s+)?(?:sessions?|interviews?|rows?)\b[^.!?;]{0,45}\b(?:missing|unscored|null|no score)\b",
          r"\bcount\s*\(\s*\*\s*\)\s+(?:excludes?|ignores?)\s+null\b"),
        c("Explains column count excludes NULL",
          r"\bcount\s*(?:\(\s*scores?\s*\)|\s+score(?:s|\s+column)?\b)\s+(?:only\s+counts?\s+non[- ]?null|(?:excludes?|ignores?|skips?)\s+(?:the\s+)?null(?:s|\s+values?)?)\b",
          r"\bcount\s*(?:\(\s*scores?\s*\)|\s+score(?:s|\s+column)?)\s+(?:includes?|counts?)\s+(?:all\s+|the\s+)?null(?:s|\s+values?)?\b"),
    ),
    (ROLE, 0, "strong"): rule(
        "Build a tiny fixture with known scored and unscored interviews, including a true zero score. Compare the SQL total-row count and nullable-column count against manually computed expected totals.",
        c("Builds a fixture distinguishing zero from NULL",
          r"\b(?:create|construct|build|seed|prepare|use)\s+(?:a\s+)?(?:small\s+|test\s+)?(?:sample|fixture|dataset|table)\b[^.!?;]{0,85}\bzero\b[^.!?;]{0,40}\bnull\b",
          r"\b(?:zero|0)\s+(?:is|means)\s+(?:the same as\s+)?null\b"),
        c("Checks both SQL totals against expectation",
          r"\b(?:run|execute|compare|test)\s+count\s*\(\s*\*\s*\)\s+(?:and|against|versus)\s+count\s*\(\s*scores?\s*\)[^.!?;]{0,70}\b(?:expected|manual(?:ly)?|known)\s+(?:totals?|counts?|results?)\b",
          r"\bcount\s*\(\s*scores?\s*\)\s+(?:counts?|includes?)\s+null\b"),
    ),
    (ROLE, 1, "partial"): rule(
        "A LEFT JOIN preserves the candidate from the left table. With no matching interview, columns from the interview table, including interview ID, are NULL; zero is the later aggregate count, not the ID.",
        c("Retains unmatched candidate",
          r"\b(?:the\s+)?candidate\s+(?:remains?|stays?|is retained|is preserved|is kept)\s+(?:in|within)\s+(?:the\s+)?(?:joined|join|resulting)\s+(?:row|result|output)\b",
          r"\bcandidate\s+(?:is\s+dropped|is\s+removed|disappears?|is\s+excluded)\b"),
        c("Right-side interview ID is NULL",
          r"\b(?:the\s+)?interview(?:s?(?:\s*\.\s*|\s+|_))?id\s+(?:is|would be|will be|becomes?)\s+null\b",
          r"\binterview(?:s?(?:\s*\.\s*|\s+|_))?id\s+(?:is|would be|will be)\s+(?:not null|zero|0|non[- ]?null)\b"),
    ),
    (ROLE, 1, "strong"): rule(
        "Use fixtures with matched and unmatched candidates. LEFT JOIN, group by candidate ID and count a non-null matched interview identifier, then assert the unmatched candidate has a count of zero.",
        c("Tests both matched and unmatched candidates",
          r"\b(?:create|seed|build|prepare|use)\s+(?:a\s+)?(?:test\s+)?candidate\s+without\s+interviews?[^.!?;]{0,55}\b(?:another|one|candidate)\s+with\s+interviews?\b"),
        c("Asserts zero using interview-ID count",
          r"\b(?:use|run|execute|compute)\s+count\s*\(\s*interviews?(?:\s*\.\s*|\s+|_)id\s*\)[^.!?;]{0,85}\b(?:assert|verify|check|expect)[^.!?;]{0,55}\b(?:unmatched candidate|candidate without interviews?)\s+(?:returns?|has|gets?)\s+(?:zero|0)\b",
          r"\bcount\s*\(\s*\*\s*\)\s+(?:returns?|gives?|produces?)\s+(?:zero|0)\s+(?:for\s+)?(?:the\s+)?unmatched\b"),
    ),
    (ROLE, 2, "partial"): rule(
        "Determine why the score is absent before assigning a value. Separate pending assessments from collection errors and examine whether missingness is associated with groups or other observed characteristics.",
        c("Investigates the cause of missing scores",
          r"\b(?:investigate|check|identify|determine|find out|understand)\s+(?:why|the reason)\b[^.!?;]{0,55}\b(?:scores?|values?)\s+(?:are|were|is)\s+missing\b",
          r"\b(?:replace|fill|impute|set)\s+(?:all\s+)?missing\s+scores?\s+(?:with|to|as)\s+(?:zero|0)\s+(?:automatically|always)\b"),
        c("Examines missingness across groups",
          r"\b(?:compare|check|measure|examine|evaluate)\s+(?:the\s+)?(?:missingness|missing scores?|missing data)\s+(?:rates?|patterns?|proportions?)\s+(?:across|between|by)\s+(?:candidate\s+)?groups?\b"),
    ),
    (ROLE, 2, "strong"): rule(
        "Calculate an observed-only baseline, then compare reasonable alternative assumptions or justified imputations rather than making missing scores zero by default. Report resulting means, sample sizes and sensitivity.",
        c("Compares observed-only and alternative assumptions",
          r"\b(?:calculate|compare|compute|recalculate)\s+(?:the\s+)?mean\s+(?:using|from)\s+observed\s+scores?\s+(?:and|against|versus)\s+(?:another|a|an)\s+(?:plausible\s+|alternative\s+|justified\s+)?(?:imputation|missing[- ]data assumption|method)\b",
          r"\b(?:always|automatically)\s+(?:replace|impute|fill)\s+missing\s+(?:scores?|values?)\s+with\s+(?:zero|0)\b"),
        c("Reports sensitivity and denominator",
          r"\b(?:report|show|disclose|present)\s+both\s+(?:means?|results?|values?)\s+and\s+(?:their\s+)?(?:denominators?|sample sizes?|counts?)\s+to\s+(?:show|assess|demonstrate|explain)\s+(?:the\s+)?sensitivity\b"),
    ),
    (ROLE, 3, "core"): rule(
        "Agree on the KPI formula, units, population and denominator. Reproduce both reports over identical filters, time windows and data versions; trace remaining discrepancies to their underlying records.",
        c("Aligns KPI definitions and computation",
          r"\b(?:align|compare|agree on|reconcile|check)\s+(?:the\s+|both\s+)?kpi\s+definitions?\s+and\s+(?:aggregation rules?|denominators?|formulas?|calculation methods?)\b"),
        c("Aligns report filters and dates",
          r"\b(?:match|align|compare|use|check)\s+(?:the\s+|same\s+|identical\s+)?filters?\s+and\s+(?:the\s+|same\s+)?(?:date ranges?|time windows?|reporting periods?)\b"),
        c("Traces discrepancies to source records",
          r"\b(?:trace|track|reconcile|investigate)\s+(?:the\s+)?(?:conflicting|discrepant|different|mismatched)\s+records?\s+(?:back\s+)?to\s+(?:the\s+)?(?:source data|source records?|raw data|original dataset)\b"),
    ),
    (ROLE, 3, "partial"): rule(
        "Begin by comparing definitions and denominators with report owners, then standardize reporting dates and filters so each report is measuring the same population.",
        c("Checks identical KPI definition and denominator",
          r"\b(?:compare|align|check|verify|agree on)\s+(?:the\s+)?kpi\s+definitions?\s+and\s+(?:the\s+)?(?:denominators?|formulas?|aggregation rules?)\b"),
        c("Matches filter and window before comparison",
          r"\b(?:match|align|use|check)\s+(?:the\s+|same\s+)?filters?\s+and\s+(?:the\s+|same\s+)?(?:time windows?|date ranges?|reporting periods?)\b"),
    ),
    (ROLE, 3, "strong"): rule(
        "Recompute each report on the same validated source snapshot and identical filters. Reconcile totals and, where they still differ, inspect the underlying records rather than choosing a convenient number.",
        c("Recalculates from same records and filters",
          r"\b(?:recalculate|recompute|rerun|reproduce)\s+both\s+reports?\s+(?:using|with|from|on)\s+(?:the\s+)?same\s+(?:source\s+)?(?:records?|dataset|data)\s+and\s+filters?\b"),
        c("Verifies agreement and investigates residuals",
          r"\b(?:assert|verify|check|confirm)\s+(?:that\s+)?(?:the\s+)?kpi\s+totals?\s+(?:agree|match|are equal)\s+and\s+(?:investigate|trace|reconcile|explain)\s+(?:any\s+)?remaining\s+(?:difference|discrepancy|variance)s?\b"),
    ),
    (ROLE, 4, "core"): rule(
        "Audit the exclusion criteria and affected row counts. Determine whether excluded records differ systematically from included ones. Recompute using alternative defensible assumptions and disclose sensitivity.",
        c("Audits exclusion rule and affected population",
          r"\b(?:review|inspect|check|audit)\s+(?:the\s+)?exclusion\s+(?:rule|criteria|policy)\s+and\s+(?:how many rows were removed|(?:the\s+)?(?:removed|excluded)\s+row\s+count)\b"),
        c("Assesses selection bias across populations",
          r"\b(?:compare|examine|check|evaluate)\s+(?:the\s+)?included\s+and\s+excluded\s+(?:groups?|records?|rows?)\s+(?:for|to assess|to check)\s+(?:selection bias|representativeness|systematic differences)\b"),
        c("Recomputes metric to inspect exclusion impact",
          r"\b(?:recompute|recalculate|calculate|compare)\s+(?:the\s+)?metric\s+with\s+and\s+without\s+(?:those\s+|the\s+|excluded\s+)?(?:records?|rows?|exclusions?)\b"),
    ),
    (ROLE, 4, "partial"): rule(
        "Test whether missingness varies with observed subgroups, variables or time. Compare excluded and retained populations before assuming results are representative.",
        c("Checks association of missingness with groups",
          r"\b(?:check|test|investigate|examine)\s+whether\s+missing\s+(?:scores?|values?|records?)\s+(?:depend on|vary with|vary by|are associated with)\s+(?:the\s+)?(?:candidate\s+)?groups?\b",
          r"\bassume\s+(?:all\s+)?missing\s+(?:records?|values?|data)\s+(?:are|is)\s+random\s+without\s+checking\b"),
        c("Compares populations for representativeness",
          r"\b(?:compare|examine|check)\s+(?:the\s+)?included\s+and\s+excluded\s+(?:records?|rows?|groups?)\s+(?:to assess|to check|for)\s+(?:representativeness|selection bias|systematic differences)\b"),
    ),
    (ROLE, 4, "strong"): rule(
        "Change the deletion-based approach if it materially biases group representation, using an explicit defensible missing-data approach. Compare sensitivity and disclose limits rather than selecting whichever improves the KPI.",
        c("Chooses an alternative if exclusion introduces bias",
          r"\bif\s+excluding\s+incomplete\s+(?:rows?|records?)\s+(?:creates?|introduces?|causes?)\s+selection bias\s*,?\s*(?:use|consider|choose|try)\s+(?:another|an alternative)\s+(?:documented\s+)?missing[- ]data\s+(?:approach|method|strategy)\b"),
        c("Checks sensitivity and discloses uncertainty",
          r"\b(?:compare|recalculate|check)\s+(?:the\s+)?metric\s+under\s+both\s+(?:approaches|assumptions|methods)\s+and\s+(?:disclose|report|explain)\s+(?:the\s+)?(?:uncertainty|sensitivity|limitations?)\b"),
    ),
    (ROLE, 5, "core"): rule(
        "Explain what changed using a plain-language metric and baseline. Describe uncertainty or limitations and distinguish association from causation. Suggest a proportionate decision or next verification step.",
        c("Communicates result in context",
          r"\b(?:describe|explain|state|present)\s+(?:the\s+)?(?:change|finding|result)\s+in\s+plain language\s+with\s+(?:the\s+)?baseline\s+and\s+(?:the\s+)?(?:magnitude|size|amount|percentage)\b"),
        c("Communicates limitations without causal overclaim",
          r"\b(?:explain|state|describe|report)\s+(?:the\s+)?(?:uncertainty|limitations?)\s+and\s+(?:distinguish|separate|differentiate)\s+(?:correlation|association)\s+from\s+causation\b",
          r"(?<!not )(?<!avoid )\bclaim\s+correlation\s+proves\s+causation\b"),
        c("Recommends verification before a decision",
          r"\b(?:recommend|suggest|propose)\s+(?:collecting|gathering|checking|validating)\s+(?:more|additional|further)\s+evidence\s+before\s+(?:changing|making|deciding)\s+(?:a\s+|the\s+)?(?:policy|decision|intervention)\b"),
    ),
    (ROLE, 6, "core"): rule(
        "Keep identifiable source versions and parameters. Store version-controlled repeatable transformation scripts and written assumptions. Run defined validation tests and record their output before releasing results.",
        c("Records versioned input and parameters",
          r"\b(?:save|store|capture|record|document)\s+(?:the\s+)?versioned\s+(?:source\s+)?data\s+(?:snapshot|version)\s+and\s+(?:the\s+)?parameters?\b"),
        c("Versions transformations and records assumptions",
          r"\b(?:version[- ]control|version|track|commit)\s+(?:the\s+)?transformation\s+scripts?\s+and\s+(?:document|record|write down)\s+(?:the\s+)?assumptions?\b"),
        c("Validates repeatable outputs before release",
          r"\b(?:run|execute|perform)\s+validation\s+tests?\s+for\s+(?:the\s+)?expected\s+(?:row counts?|totals?|results?)\s+before\s+(?:publishing|releasing|reporting)\b"),
    ),
}

# Common alternative phrasings. A match must still state the substantive
# relationship, not merely mention the relevant SQL or statistical term.
_ALTERNATIVES = {
    (0,"partial",0): r"\b(?:a |the )?session\s+count\s+(?:includes?|counts?|retains?)\s+(?:all\s+)?(?:unscored|unevaluated|incomplete)\s+(?:sessions?|interviews?|rows?)\b",
    (0,"partial",1): r"\bcount\s*\(\s*scores?\s*\)\s+(?:counts?|includes?)\s+(?:only\s+)?(?:non[- ]?null|present|observed)\s+(?:scores?|values?|rows?)\b",
    (0,"strong",0): r"\b(?:create|build|seed|use|prepare)\s+(?:a\s+)?(?:tiny\s+|small\s+|test\s+)?(?:table|fixture|dataset|sample)\b[^.!?;]{0,65}\bnull\b[^.!?;]{0,45}\b(?:zero|0)\b",
    (0,"strong",1): r"\b(?:compare|check|verify)\s+(?:the\s+)?(?:row count|session count)\s+and\s+(?:the\s+)?(?:non[- ]?null score count|scored interview count)\s+(?:against|with)\s+(?:the\s+)?(?:hand[- ]calculated|manual|expected)\s+totals?\b",
    (1,"partial",0): r"\b(?:the\s+)?left\s+join\s+(?:preserves?|retains?|keeps?|includes?)\s+(?:the\s+|each\s+|an?\s+)?(?:unmatched candidate|candidate without interviews?)\b",
    (1,"partial",1): r"\b(?:the\s+)?(?:right[- ]side|interview[- ]table)\s+columns?\s+(?:are|will be|would be)\s+null\b",
    (1,"strong",0): r"\b(?:seed|make|create|test|use)\s+(?:a\s+)?(?:fixture|sample|dataset|case)\s+with\s+(?:both\s+)?matched\s+and\s+unmatched\s+candidates?\b",
    (1,"strong",1): r"\bcount\s+the\s+(?:non[- ]?null\s+)?interview\s+ids?\s+(?:and|then)\s+(?:assert|check|verify|expect)\s+(?:a\s+)?(?:count|total)\s+of\s+(?:zero|0)\s+(?:for\s+)?(?:the\s+)?unmatched\s+candidate\b",
    (2,"partial",0): r"\b(?:trace|identify|check|inspect|verify)\s+(?:the\s+)?(?:reason|cause|source)\s+of\s+(?:the\s+)?missing\s+scores?\b",
    (2,"partial",1): r"\b(?:inspect|assess|compare|check|plot)\s+(?:the\s+)?distribution\s+of\s+missing\s+(?:values?|scores?)\s+(?:by|across|between)\s+(?:candidate\s+)?(?:sub)?groups?\b",
    (2,"strong",0): r"\b(?:compare|recalculate|compute|calculate)\s+(?:an?\s+)?(?:complete[- ]case|observed[- ]only)\s+mean\s+(?:against|with|and)\s+(?:an?\s+)?(?:imputed|alternative)\s+(?:mean|estimate)\b",
    (2,"strong",1): r"\b(?:show|report|disclose|publish)\s+(?:the\s+)?effect\s+of\s+(?:the\s+)?assumptions?\s+on\s+(?:the\s+)?means?\s+and\s+(?:their\s+)?(?:sample sizes?|denominators?|counts?)\b",
    (3,"core",0): r"\b(?:verify|confirm|check|match)\s+(?:that\s+)?both\s+reports?\s+use\s+(?:the\s+)?same\s+(?:kpi\s+)?formula\s+and\s+(?:the\s+)?(?:denominator|population)\b",
    (3,"core",1): r"\b(?:make|ensure|verify)\s+(?:the\s+)?(?:reports?\s+)?(?:time period|date range|time window)s?\s+and\s+(?:the\s+)?filters?\s+(?:are\s+)?(?:identical|the same|consistent)\b",
    (3,"core",2): r"\b(?:drill|dig|go)\s+(?:down|back)\s+(?:to|into)\s+(?:the\s+)?underlying\s+(?:records?|rows?)\s+to\s+(?:identify|locate|explain|find)\s+(?:the\s+)?(?:cause|mismatch|discrepancy)\b",
    (3,"partial",0): r"\b(?:verify|confirm|check)\s+(?:that\s+)?both\s+reports?\s+use\s+(?:the\s+)?same\s+formula\s+and\s+(?:the\s+)?denominator\b",
    (3,"partial",1): r"\b(?:match|align|standardize)\s+(?:the\s+)?reporting\s+periods?\s+and\s+(?:the\s+)?filters?\b",
    (3,"strong",0): r"\b(?:rerun|recompute|recalculate|reproduce)\s+both\s+(?:kpis?|reports?)\s+(?:on|from|using)\s+(?:an?\s+|the\s+)?identical\s+source\s+(?:snapshot|dataset|data)\b[^.!?;]{0,40}\b(?:same|identical)\s+filters?\b",
    (3,"strong",1): r"\b(?:compare|reconcile|check)\s+(?:the\s+)?recomputed\s+totals?\s+(?:and|then)\s+(?:trace|inspect|investigate)\s+(?:any\s+)?residual\s+(?:differences?|discrepancies?)\b",
    (4,"core",0): r"\b(?:audit|inspect|verify|review)\s+(?:which|why)\s+(?:records?|rows?)\s+(?:were\s+)?excluded\s+and\s+(?:count|quantify)\s+(?:the\s+)?(?:affected|excluded)\s+(?:rows?|records?)\b",
    (4,"core",1): r"\b(?:check|assess|test|compare)\s+whether\s+excluded\s+(?:records?|rows?|groups?)\s+(?:differ|are different)\s+systematically\s+from\s+(?:the\s+)?(?:retained|included)\s+(?:records?|rows?|groups?)\b",
    (4,"core",2): r"\b(?:calculate|compare|recompute|recalculate)\s+(?:the\s+)?metric\s+under\s+(?:alternative|different)\s+missing[- ]data\s+assumptions?\b",
    (4,"partial",0): r"\b(?:test|inspect|compare|check)\s+whether\s+missingness\s+(?:varies|differs)\s+(?:across|by|between)\s+(?:the\s+)?(?:sub)?groups?\b",
    (4,"partial",1): r"\b(?:compare|check|assess)\s+whether\s+(?:the\s+)?excluded\s+(?:rows?|records?|groups?)\s+(?:differ|are different)\s+from\s+(?:the\s+)?retained\s+(?:rows?|records?|groups?)\b",
    (4,"strong",0): r"\b(?:switch|change)\s+to\s+(?:a\s+|an\s+)?(?:justified|documented|defensible)\s+imputation\s+(?:method|approach|strategy)\s+if\s+(?:complete[- ]case\s+)?(?:deletion|exclusion)\s+(?:introduces|causes|creates)\s+bias\b",
    (4,"strong",1): r"\b(?:quantify|show|check|compare)\s+(?:the\s+)?sensitivity\s+of\s+(?:the\s+)?metric\s+and\s+(?:report|disclose|explain)\s+(?:the\s+)?(?:limitations?|uncertainty)\b",
    (5,"core",0): r"\b(?:explain|summarize|describe|present)\s+(?:the\s+)?(?:change|finding|result)\s+(?:using|with)\s+(?:simple|clear)\s+language\s+and\s+(?:a\s+|the\s+)?(?:baseline|comparison)\b",
    (5,"core",1): r"\b(?:report|explain|describe|state)\s+(?:the\s+)?(?:uncertainty|limitations?)\s+and\s+(?:clarify|state|explain)\s+(?:that\s+)?(?:association|correlation)\s+(?:is|represents)\s+(?:a\s+|an\s+)?limited\s+(?:finding|relationship|observation)\b",
    (5,"core",2): r"\b(?:recommend|suggest|propose)\s+(?:a\s+|an\s+)?(?:follow[- ]up|verification)\s+(?:analysis|test|study)\s+before\s+(?:a\s+|the\s+)?(?:policy|decision|action)\b",
    (6,"core",0): r"\b(?:record|store|keep|document|capture)\s+(?:the\s+)?source\s+data\s+versions?\s+and\s+(?:the\s+)?(?:analysis|run|query)\s+parameters?\b",
    (6,"core",1): r"\b(?:keep|store|commit|save)\s+(?:the\s+)?transformation\s+(?:code|scripts?)\s+in\s+(?:git|version control)\s+and\s+(?:document|record)\s+(?:the\s+)?assumptions?\b",
    (6,"core",2): r"\b(?:run|perform|execute)\s+(?:automated\s+)?(?:data[- ]quality|reconciliation|validation)\s+checks?\s+(?:on|of|for)\s+(?:the\s+)?(?:output|result)\s+before\s+(?:release|publishing|reporting)\b",
}
for (_index, _variant, _criterion), _alternative in _ALTERNATIVES.items():
    _check = RULES[(ROLE, _index, _variant)]["checks"][_criterion]
    _check["pattern"] = "(?:" + _check["pattern"] + "|" + _alternative + ")"

CASES.extend([
((ROLE,0,"partial"), "The session count includes unscored interviews. COUNT(score) counts only non-null scores.", [0,1]),
((ROLE,0,"strong"), "Build a tiny table with one NULL and one zero. Compare the row count and non-null score count against hand-calculated totals.", [0,1]),
((ROLE,1,"partial"), "The left join keeps the unmatched candidate. The right-side columns are null.", [0,1]),
((ROLE,1,"strong"), "Seed a fixture with both matched and unmatched candidates. Count the non-null interview IDs and verify a count of zero for the unmatched candidate.", [0,1]),
((ROLE,2,"partial"), "Trace the cause of missing scores. Inspect the distribution of missing values by subgroups.", [0,1]),
((ROLE,2,"strong"), "Compare a complete-case mean against an imputed mean. Show the effect of the assumptions on the means and their sample sizes.", [0,1]),
((ROLE,3,"core"), "Verify that both reports use the same formula and denominator. Ensure the date ranges and filters are identical. Drill down into underlying records to identify the cause.", [0,1,2]),
((ROLE,3,"partial"), "Verify both reports use the same formula and denominator. Standardize reporting periods and filters.", [0,1]),
((ROLE,3,"strong"), "Rerun both KPIs on an identical source snapshot with the same filters. Compare the recomputed totals and investigate residual differences.", [0,1]),
((ROLE,4,"core"), "Audit which records were excluded and quantify the affected rows. Assess whether excluded records differ systematically from retained records. Compare the metric under alternative missing-data assumptions.", [0,1,2]),
((ROLE,4,"partial"), "Test whether missingness differs across subgroups. Check whether the excluded rows differ from the retained rows.", [0,1]),
((ROLE,4,"strong"), "Switch to a justified imputation method if complete-case deletion introduces bias. Show the sensitivity of the metric and explain the uncertainty.", [0,1]),
((ROLE,5,"core"), "Summarize the finding using simple language and a baseline. Report the limitations and clarify that association is a limited observation. Propose a follow-up study before a decision.", [0,1,2]),
((ROLE,6,"core"), "Record source data versions and query parameters. Keep transformation code in Git and document the assumptions. Perform data-quality checks on the output before release.", [0,1,2]),
])

# Common spoken forms and reversed fixture ordering found in an independent
# natural-answer review. Keep exact excerpts and original criterion meaning.
def _spoken(index, variant, check, pattern):
    item=RULES[(ROLE,index,variant)]["checks"][check]
    item["pattern"]=r"(?:"+item["pattern"]+r")|(?:"+pattern+r")"

_spoken(0,"partial",0,r"\b(?:sessions?|interviews?)\s+(?:count\s+)?includes?\s+(?:interviews?|sessions?|rows?)\s+(?:that\s+)?(?:are(?:n't| not)\s+(?:graded|scored)(?:\s+yet)?|remain\s+ungraded)\b")
_spoken(0,"partial",1,r"\bcount\s+(?:of\s+)?scores?\s+(?:excludes?|ignores?|skips?)\s+(?:those\s+|the\s+)?null(?:\s+values?)?\b")
# Reject the converse in SQL speech as well as SQL notation.
RULES[(ROLE,0,"partial")]["checks"][1]["reject"] += r"|\bcount\s+(?:of\s+)?scores?\s+(?:counts?|includes?)\s+(?:those\s+|all\s+|the\s+)?null\b"
_spoken(0,"strong",0,r"\b(?:make|create|build|seed|prepare)\s+(?:a\s+)?(?:small\s+|tiny\s+|test\s+)?(?:table|sample|fixture|dataset)\b.{0,80}\b(?:zero|0)\s+(?:score|value)\b.{0,45}\bnull\s+(?:score|value)\b")
_spoken(0,"strong",1,r"\b(?:compare|run|test|execute)\s+count\s+(?:star|asterisk)\s+and\s+count\s+(?:of\s+)?scores?\b.{0,75}\b(?:expected|manual|known)\s+(?:totals?|counts?|results?)\b")
_spoken(1,"strong",0,r"\b(?:create|seed|build|prepare|use)\s+(?:one|a)\s+candidate\s+with\s+(?:an?\s+)?interviews?\b.{0,70}\b(?:another|one|a\s+second)\s+(?:candidate\s+)?with\s+(?:no|zero)\s+interviews?\b")
_spoken(2,"partial",0,r"\b(?:ask|check|investigate|determine)\s+(?:if|whether)\b.{0,55}\b(?:grader|reviewer|grading|assessment)\b.{0,55}\b(?:pending|hasn't finished|unfinished|missing scores?)\b")
_spoken(2,"partial",1,r"\b(?:compare|check|measure|examine|assess)\s+(?:missingness|missing data|missing scores?)\s+(?:rates?|patterns?|proportions?)\s+(?:across|between|by)\s+(?:candidate\s+)?(?:cohorts?|groups?|segments?)\b")
