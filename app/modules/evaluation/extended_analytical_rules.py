"""Curated analytical-role interview references.

These checks recognize affirmative methodological statements rather than
semantic truth. They are intentionally conservative and the corpus is a
synthetic engineering test, not an independently calibrated hiring rubric.
"""
RULES={}
CASES=[]

def claim(action, subject, detail):
    # Require an action/relation and a subject plus substantive qualifier in
    # one bounded sentence. Consume the exact excerpt rather than a token.
    return rf"(?=.*\b(?:{action})\b)(?=.*\b(?:{subject})\b)(?=.*\b(?:{detail})\b)(?=.*\b(?:would|should|using|against|with|from|to|for|on|between|after|when|because|before|separately|then)\b).{{12,400}}"

def entry(role,index,variant,outline,criteria,wrong):
    key=(role,index,variant)
    checks=[]
    examples=[]
    for label,action,subject,detail,reject,sample in criteria:
        rule={"label":label,"pattern":claim(action,subject,detail)}
        if reject:rule["reject"]=reject
        checks.append(rule)
        examples.append(sample.rstrip("."))
    RULES[key]={"checks":checks,"outline":outline}
    CASES.extend([(key,". ".join(examples)+".",list(range(len(checks)))),
                  (key,examples[0]+".",[0]),(key,examples[1]+".",[1]),(key,wrong,[]),
                  (key,". ".join(e.replace("I would ","I would not ",1) for e in examples)+".",[])])

D="data-scientist"
F="financial-analyst"
A=r"check(?:s|ed|ing)?|inspect(?:s|ed|ing)?|review(?:s|ed|ing)?|verify|verified|audit(?:s|ed|ing)?|examine(?:s|d)?"
C=r"compar(?:e|es|ed|ing)|contrast(?:s|ed|ing)?|match(?:es|ed|ing)?|align(?:s|ed|ing)?"
T=r"test(?:s|ed|ing)?|measure(?:s|d|ing)?|evaluate(?:s|d|ing)?|estimat(?:e|es|ed|ing)|assess(?:es|ed|ing)?"
R=r"record(?:s|ed|ing)?|document(?:s|ed|ing)?|show(?:s|ed|ing)?|report(?:s|ed|ing)?|disclos(?:e|es|ed|ing)|explain(?:s|ed|ing)?"
U=r"use(?:s|d|ing)?|select(?:s|ed|ing)?|choos(?:e|es|ing)|chose|comput(?:e|es|ed|ing)|calculat(?:e|es|ed|ing)"
S=r"split(?:s|ting)?|separate(?:s|d|ing)?|partition(?:s|ed|ing)?|hold out|holdout"
N=r"track(?:s|ed|ing)?|monitor(?:s|ed|ing)?|measure(?:s|d|ing)?|log(?:s|ged|ging)?"
B=r"reconcile(?:s|d|ing)?|trace(?:s|d|ing)?|match(?:es|ed|ing)?|verify|verified"
P=r"fit(?:s|ted|ting)?|learn(?:s|ed|ing)?|train(?:s|ed|ing)?|estimate(?:s|d|ing)?"
# Core 0: validation versus deployed performance.
entry(D,0,"partial","Check whether validation reflects the actual deployment population and time period; inspect leakage caused by overlapping users or fitting on the validation set.",[
 ("Checks representative split",C+r"|"+A,r"validation (?:split|set|population)|holdout",r"deployment population|production population|future period|chronological|time order",r"random split always represents production","I would compare the validation split against the deployment population."),
 ("Checks overlap or leakage",A+r"|"+T,r"overlap(?:ping)? (?:users|groups|records)|data leakage|target leakage|duplicate records|preprocessing",r"train(?:ing)?|validation|holdout",r"fit preprocessing on (?:all|validation) data","I would audit duplicate records shared by training and validation.")],
 "I would trust the training accuracy and release the model again.")
entry(D,0,"strong","Compare recent deployment feature distributions against training, then check labeled performance by affected segments before attributing the change to drift.",[
 ("Compares feature drift",C+r"|"+T,r"feature distributions?|input distributions?",r"training|historical|baseline",r"accuracy alone proves drift","I would compare recent feature distributions against the training baseline."),
 ("Checks segment performance with labels",T+r"|"+A,r"performance|errors?|recall|precision",r"labeled|labelled|ground truth|actual outcomes|affected segments?",r"unlabeled accuracy proves drift","I would measure errors using labeled outcomes for affected segments.")],
 "I would call every performance drop drift and retrain immediately.")
# Core 1: rare positive event evaluation.
entry(D,1,"partial","Use precision and recall to expose missed rare positives and false alarms; look at the corresponding false-negative and false-positive counts.",[
 ("Identifies recall for rare positives",U+r"|"+R,r"recall|sensitivity",r"actual positives?|missed positives?|false negatives?|minority class",r"recall measures false positives","I would use recall to measure missed positives among actual positive cases."),
 ("Checks precision or false alarms",U+r"|"+T+r"|"+A,r"precision|false positive rate|false positives?",r"predicted positives?|false alarms?|alerts?",r"accuracy alone|precision measures missed positives","I would measure precision to understand false alarms among predicted positives.")],
 "I would report total accuracy alone because the event is rare.")
entry(D,1,"strong","Compare thresholds on held-out validation data and choose a threshold according to the cost of false negatives versus false positives, explaining the trade-off.",[
 ("Evaluates thresholds on held-out data",T+r"|"+C,r"thresholds?|cutoffs?",r"held.out|validation set|precision.recall curve",r"tune thresholds? on the test set","I would compare several thresholds on a held-out validation set."),
 ("Accounts for both error costs",C+r"|"+T+r"|"+R,r"cost of false negatives?|false.negative costs?",r"false positives?|false alarms?|trade.off",r"all errors cost the same","I would compare the cost of false negatives with false positive costs.")],
 "I would choose the first threshold without comparing any costs.")
# Core 2: complexity versus benefit.
entry(D,2,"partial","Use the existing production model or a simpler model as the baseline and evaluate both against the same untouched holdout.",[
 ("Selects meaningful baseline",U+r"|"+C,r"baseline|benchmark|reference model",r"simpler model|existing model|current production model",r"compare against training accuracy alone","I would use the existing model as a baseline."),
 ("Uses a common held-out evaluation",C+r"|"+T,r"both models|same models|candidate and baseline",r"same holdout|same test set|held.out sample",r"different evaluation sets","I would evaluate both models on the same holdout.")],
 "I would compare the complicated model against its own training score.")
entry(D,2,"strong","Estimate the improvement against a simpler reference with uncertainty and compare inference latency or maintenance cost under realistic conditions.",[
 ("Measures improvement with uncertainty",T+r"|"+C,r"improvement|gain|difference",r"confidence interval|uncertainty|bootstrap|sampling variation",r"every small gain is significant","I would estimate the model improvement with a confidence interval."),
 ("Measures cost of complexity",C+r"|"+T,r"latency|inference time|maintenance cost|operational cost",r"baseline|simpler model|production load|realistic traffic",r"latency is irrelevant","I would measure inference latency under realistic production load.")],
 "I would always deploy the most complicated model.")
# Extra core 3: leakage prevention.
entry(D,3,"core","Separate training from validation by time or entity as appropriate, and fit preprocessing solely on training before applying transformations to validation.",[
 ("Separates time or groups in split",S+r"|"+A,r"training|train data",r"chronological|time order|future period|by group|by user|entity|validation period",r"train on future (?:records|data|observations)","I would split training records from the validation period chronologically."),
 ("Fits preprocessing only on training",P,r"preprocessing|imputer|scaler|encoder|feature selection",r"training data only|only (?:the )?train(?:ing)?(?: data| set)?|training set only",r"fit (?:the )?(?:scaler|imputer|preprocessing) on (?:all|validation|test) data","I would fit the scaler on training data only.")],
 "I would preprocess the combined dataset before random validation.")
entry(D,3,"partial","Inspect the train-validation boundary first for duplicate entities or future records and trace when features became available.",[
 ("Inspects boundary for overlap",A+r"|"+T,r"validation split|train.validation split|split boundary|training and validation",r"overlap(?:ping)?|duplicate(?:s)?|same users?|entity|future records?",r"shared examples are acceptable","I would inspect the train-validation split for overlapping users."),
 ("Traces feature availability",A+r"|"+R,r"feature availability|feature timestamps?|feature creation time",r"prediction time|label time|future information|before prediction",r"use features from the future","I would check feature timestamps against the prediction time.")],
 "I would tune the hyperparameters first and trust the available features.")
entry(D,3,"strong","Re-run validation after enforcing the correct split and training-only transformations; verify zero duplicate entities or future information crossing boundaries.",[
 ("Re-evaluates corrected validation",T+r"|"+C,r"validation performance|validation score|holdout metrics?",r"corrected split|chronological split|training.only preprocessing|group split",r"validate on training data","I would re-test validation performance after the corrected split."),
 ("Verifies separation",A+r"|"+T,r"entity overlap|duplicate records?|duplicate users?|future features?|data leakage",r"train(?:ing)? and validation|between splits|prediction time|across boundaries",r"duplicate users are harmless","I would check duplicate users between training and validation.")],
 "I would check the training accuracy alone after editing the split.")
# Extra core 4: minority recall.
entry(D,4,"core","Examine confusion matrix errors for the minority class and test threshold changes with precision and recall under the real costs of mistakes.",[
 ("Inspects minority errors",A+r"|"+T,r"confusion matrix|false negative count|false negatives?",r"minority class|rare positives?|positive class",r"accuracy alone","I would inspect false negatives in the minority class confusion matrix."),
 ("Evaluates threshold trade-off",T+r"|"+C,r"thresholds?|cutoffs?",r"precision and recall|precision.recall|false positive cost|error costs?",r"always lower the threshold","I would test thresholds using precision and recall.")],
 "I would maximize accuracy by predicting the majority label.")
entry(D,4,"partial","Check class balance and baseline rare-positive prevalence; verify that held-out data represent positive cases before changing the model.",[
 ("Checks rare-positive prevalence",A+r"|"+T,r"class distribution|class balance|prevalence|positive rate",r"minority class|rare positives?|held.out|validation set",r"ignore the rare class","I would check rare-positive prevalence on the validation set."),
 ("Checks representative validation data",A+r"|"+C,r"positive cases?|minority examples?|positive samples?",r"representative|held.out|validation set|production population",r"remove all minority examples","I would verify that positive cases in the holdout are representative.")],
 "I would assume the model is good because the overall accuracy is high.")
entry(D,4,"strong","A threshold change may raise recall while increasing false alarms. Compare that trade-off against the real error costs before deciding.",[
 ("Explains recall/precision trade-off",R+r"|"+C,r"recall|sensitivity",r"precision|false positives?|false alarms?",r"recall and precision always increase together","I would explain how higher recall can increase false alarms."),
 ("Compares costs before choosing",C+r"|"+T,r"false.negative costs?|cost of (?:a )?missed event",r"false positives?|false alarms?|alert workload",r"all errors have equal cost","I would compare the cost of a missed event with false positive costs.")],
 "I would raise recall regardless of the number of false alarms.")
# Extra core 5: meaningful improvement.
entry(D,5,"core","Measure candidate and baseline on the same untouched representative holdout, using an uncertainty-aware estimate of the difference.",[
 ("Tests on common held-out set",C+r"|"+T,r"candidate and baseline|both models",r"same holdout|same test set|held.out sample",r"compare training scores","I would test the candidate and baseline on the same holdout."),
 ("Quantifies uncertainty",T+r"|"+U,r"difference|improvement|gain",r"confidence interval|bootstrap|sampling variation|uncertainty",r"every increase is significant","I would estimate the improvement with a confidence interval.")],
 "I would count a tiny training-score increase as guaranteed improvement.")
# Extra core 6: deployment monitoring.
entry(D,6,"core","Monitor feature quality or distribution shifts and labeled performance over time, with alert thresholds and a safe fallback or rollback plan.",[
 ("Monitors data quality or drift",N,r"feature distributions?|data quality|input distributions?|missing values|data drift",r"baseline|training distribution|over time|alert threshold|deployment",r"ignore data drift","I would monitor feature distributions against the training baseline."),
 ("Monitors performance and fallback",N+r"|"+R,r"labeled performance|labelled performance|ground truth|production errors?|production metrics?",r"fallback|rollback|alert|threshold|over time",r"always keep the model deployed","I would monitor labeled performance with a rollback threshold.")],
 "I would release the model and assume its performance remains stable.")
# Financial Analyst core 0: actual costs exceed budget.
entry(F,0,"partial","Reconcile actual ledger and invoice records to the approved budget, then obtain purchasing or quantity records to separate rate and volume drivers.",[
 ("Reconciles expense records",B,r"ledger entries?|invoices?|expense ledger|actual expenses?",r"approved budget|budgeted expenses|budget line",r"assume the ledger is always correct","I would reconcile ledger entries to the approved budget."),
 ("Checks quantities and rates",A+r"|"+B,r"purchase records?|purchase orders?|quantity records?|units purchased",r"price|unit cost|rate|quantity|volume",r"all variance comes from price","I would check purchase records for unit cost and quantity.")],
 "I would use only the final total from the dashboard.")
entry(F,0,"strong","Calculate separate price/rate and volume effects, then reconcile the sum to the actual variance and verify the largest driver against source records.",[
 ("Separates rate and volume effects",U+r"|"+S+r"|"+C,r"price variance|rate variance|price effect|rate effect",r"volume variance|quantity variance|volume effect|quantity effect",r"price and volume are the same","I would calculate the price variance separately from the volume variance."),
 ("Reconciles drivers to records",B,r"variance drivers?|variance bridge|expense variance|largest driver",r"actual variance|ledger|invoices?|source records?",r"assume the largest driver","I would reconcile the expense variance with source records.")],
 "I would attribute the whole variance to overspending without evidence.")
# Financial Analyst core 1: uncertain forecast.
entry(F,1,"partial","Document assumptions about sales volume, price and timing, using dated source evidence and the baseline period.",[
 ("Records volume and price assumptions",R,r"sales volume|units sold|customer demand",r"selling price|unit price|price assumptions?|pricing",r"assume sales volume is fixed forever","I would document sales volume and selling price assumptions."),
 ("Records source and timing",R+r"|"+A,r"forecast assumptions?|baseline assumptions?|forecast drivers?",r"source data|baseline period|as.of date|seasonality|timing",r"hide the assumptions","I would document forecast assumptions with the source data and baseline period.")],
 "I would choose a sales number and leave the assumptions implicit.")
entry(F,1,"strong","Vary uncertain assumptions independently and compare plausible downside/base/upside scenarios, explaining sensitivity of the forecast rather than promising a result.",[
 ("Tests sensitivity of individual drivers",T+r"|"+C+r"|vary|varies",r"volume|unit price|sales assumption|forecast driver",r"sensitivity|one at a time|plausible range|different values",r"all forecasts use a single fixed assumption","I would test sensitivity of the sales assumption across a plausible range."),
 ("Compares multiple scenarios",C+r"|"+T,r"base case|baseline scenario|base scenario",r"downside|upside|adverse case|optimistic case",r"only consider the best case","I would compare the base scenario with downside and upside cases.")],
 "I would increase all sales assumptions to reach the target.")
# Financial Analyst core 2: conflicting monthly revenue.
entry(F,2,"partial","First align reporting period and cutoff or recognition rules, then reconcile report figures to source ledger/invoice records.",[
 ("Aligns period and cutoff",C+r"|"+A,r"reporting periods?|month|monthly reports?",r"cutoff|cut.off|recognition polic|recognition rules",r"different months can be compared directly","I would align the reporting periods and cutoff rules."),
 ("Traces differences to source records",B,r"revenue difference|revenue totals?|report totals?",r"general ledger|ledger entries?|invoices?|source records?",r"choose whichever report is higher","I would reconcile revenue totals against the general ledger.")],
 "I would choose the report with the most revenue.")
entry(F,2,"strong","State the reconciled amount and remaining difference separately. Disclose unresolved items and assumptions with the sources or affected period, avoiding false precision.",[
 ("Separates confirmed and unresolved values",R+r"|"+S,r"reconciled amount|verified amount|confirmed revenue",r"remaining difference|unresolved variance|unresolved amount",r"treat uncertainty as zero","I would show the reconciled amount separately from the remaining difference."),
 ("Documents unresolved assumptions",R,r"unresolved items?|assumptions?|uncertainty",r"source records?|affected period|range|cutoff|pending verification",r"conceal the unresolved variance","I would disclose unresolved items with the affected period and source records.")],
 "I would round the difference away and present the estimate as final.")
# Financial Analyst extra core 3: repeated forecast misses.
entry(F,3,"core","Compare historical forecasts with actual results, calculate forecast bias/error over time, and separate volume, pricing or timing assumptions to identify drivers.",[
 ("Compares forecasts and actuals",C+r"|"+T,r"historical forecasts?|previous forecasts?|forecast errors?",r"actual results?|actuals|actual figures|bias|trend over time",r"skip comparing forecasts to actual results","I would compare historical forecasts with actual results for recurring bias."),
 ("Investigates separate drivers",A+r"|"+S+r"|"+C,r"forecast drivers?|sales volume|volume assumptions?|demand assumptions?",r"pricing|price assumptions?|timing|seasonality|unit cost",r"assume all errors come from one driver","I would examine volume assumptions separately from pricing and timing.")],
 "I would adjust the result upwards every month without tracing why.")
entry(F,3,"partial","Start with dated forecast versions and actual results, aligning the time periods before calculating signed deviations.",[
 ("Collects comparable historical results",R+r"|collect|obtain|retrieve|"+C,r"forecast versions?|historical forecasts?",r"actual results?|actuals|actual figures",r"discard historical forecasts","I would collect historical forecasts and actual results."),
 ("Aligns period before measuring error",C+r"|"+U,r"periods?|months?|forecast errors?|deviations?",r"same period|reporting period|aligned periods?|signed error|actual minus forecast",r"compare different months directly","I would calculate signed error for each aligned reporting period.")],
 "I would revise the projection until it matches the target.")
entry(F,3,"strong","Backtest the revised assumptions with a historical holdout, compare its error to the previous forecast and inspect any remaining bias.",[
 ("Backtests revised assumptions",T+r"|backtest(?:s|ed|ing)?",r"revised forecast|revised assumptions?|updated model",r"historical holdout|unseen months?|held.out period|past periods?",r"only test on the fitted months","I would backtest the revised forecast on historical holdout periods."),
 ("Compares forecast errors",C+r"|"+T,r"forecast errors?|forecast bias|deviations?",r"previous forecast|original forecast|baseline forecast|actual results?",r"compare only desired targets","I would compare forecast errors against the previous forecast.")],
 "I would simply ask leadership whether the revised forecast looks better.")
# Financial Analyst extra core 4: cash-flow timing.
entry(F,4,"core","Compare cash-flow timing using present values under a consistent discount rate and equivalent forecast horizon; test sensitivity to uncertain cash-flow or discount assumptions.",[
 ("Uses consistent present-value comparison",U+r"|"+C,r"present value|discounted cash flows?|npv",r"same discount rate|consistent discount rate|common discount rate|same forecast horizon|consistent horizon",r"sum cash flows without discounting","I would calculate present value using the same discount rate for both projects."),
 ("Tests uncertain cash-flow inputs",T+r"|"+C,r"cash.flow assumptions?|discount rate|future cash flows?",r"sensitivity|plausible range|downside|scenarios?",r"the future cash flows are guaranteed","I would test sensitivity to a plausible range of future cash flows.")],
 "I would compare only the nominal totals.")
entry(F,4,"partial","Verify that the cash flows share the same currency, time period and discount-rate basis; distinguish assumptions about risk or inflation.",[
 ("Checks consistent time/rate basis",A+r"|"+C,r"discount rates?|cash.flow timing|cash.flow schedules?",r"common basis|same period|consistent period|same currency|same timing basis|consistent assumptions?",r"use unrelated discount rates without justification","I would verify that discount rates use a common basis."),
 ("Checks risk or inflation assumptions",A+r"|"+R,r"risk assumptions?|inflation assumptions?|currency assumptions?",r"consistent|both projects|same basis|real and nominal|documented",r"mix real and nominal rates","I would document consistent inflation assumptions for both projects.")],
 "I would assume timing and risk are irrelevant.")
entry(F,4,"strong","A ranking can reverse when later cash flows are discounted more heavily or if timing/amount assumptions change. Compare sensitivity of relative present values.",[
 ("Explains effect of later flows",R+r"|"+C,r"later cash flows?|delayed cash flows?|future receipts?",r"discount rates?|higher discount|lower present value|present value",r"later cash flows always have greater present value","I would explain how higher discount rates reduce the present value of later cash flows."),
 ("Tests ranking robustness",T+r"|"+C,r"relative present values?|project ranking|rankings?|relative npv",r"cash.flow scenarios?|discount rate scenarios?|sensitivity|plausible range",r"assume the ranking is fixed","I would test the relative present values under discount rate scenarios.")],
 "I would always choose the larger nominal sum.")
# Financial Analyst extra core 5: leadership variance.
entry(F,5,"core","State the size and relevant period of the variance; reconcile source records, separate confirmed drivers from estimates and communicate unresolved uncertainty.",[
 ("Quantifies variance with scope",U+r"|"+R,r"variance amount|variance size|budget variance|actual minus budget",r"reporting period|affected period|relevant month|budget line",r"hide the variance","I would report the variance amount with the affected reporting period."),
 ("Separates confirmed from estimates",S+r"|"+R+r"|"+B,r"verified drivers?|confirmed drivers?|reconciled records?",r"estimates?|uncertainty|unresolved items?|pending verification",r"present estimates as verified facts","I would separate confirmed drivers from estimates and unresolved items.")],
 "I would present the unexplained variance as resolved.")
# Financial Analyst extra core 6: revised budget reliability.
entry(F,6,"core","Reconcile model inputs against approved source records, check scenario sensitivity and formula behavior, then document the revision and review trail.",[
 ("Reconciles budget model inputs",B+r"|"+A,r"budget model inputs?|input values?|revised budget inputs?",r"source records?|approved assumptions?|ledger entries?|approved budget",r"ignore source records","I would reconcile revised budget inputs with approved assumptions."),
 ("Tests model and documents revision",T+r"|"+R,r"scenario tests?|sensitivity tests?|formula checks?|budget scenarios?",r"revision log|version history|documented|audit trail|review trail",r"overwrite the revision history","I would record scenario tests in the revision log.")],
 "I would trust the revised total because the spreadsheet opened.")
# Initial core questions use affirmative method checks in extended interviews.
entry(D,0,"core","Investigate mismatches between deployment and validation distributions, and audit the original split and preprocessing for leakage or unrepresentative populations.",[
 ("Checks deployment distribution against training",C+r"|"+T,r"feature distributions?|input distributions?|data distributions?",r"training|validation|original dataset|baseline distribution",r"treat every performance drop as drift","I would compare production input distributions against training distributions."),
 ("Audits validation design",A+r"|"+T,r"validation split|validation design|data leakage|preprocessing",r"deployment population|time order|target leakage|training and validation|chronological|duplicate records?",r"fit preprocessing on (?:all|validation) data","I would audit the validation split for time order and duplicate records.")],
 "I would assume a successful validation means production is reliable.")
entry(D,1,"core","Use precision and recall or precision-recall analysis for rare positives and choose a threshold based on the relative cost of missed events and false alarms.",[
 ("Chooses metrics suited to imbalance",U+r"|"+T,r"precision|recall|pr auc|precision.recall",r"rare positives?|false negatives?|false alarms?|minority class|positive class",r"accuracy alone is sufficient","I would measure precision and recall for the rare positive class."),
 ("Accounts for error costs when choosing thresholds",C+r"|"+T+r"|"+U,r"thresholds?|cutoffs?",r"false negative cost|false positive cost|error costs?|cost of missed|cost of false",r"all errors have equal cost","I would evaluate classification thresholds against false negative cost.")],
 "I would rely solely on total accuracy.")
entry(D,2,"core","Compare the complex model with a simpler baseline on the same representative holdout, and assess added latency, maintenance, or resource costs before deploying.",[
 ("Compares common held-out performance",C+r"|"+T,r"baseline|simpler model|existing model",r"same holdout|same test set|held.out sample",r"training accuracy alone","I would compare the simpler baseline on the same holdout."),
 ("Accounts for operational costs",T+r"|"+C+r"|"+A,r"latency|inference time|maintenance costs?|resource costs?|operational costs?",r"production load|baseline|simpler model|deployment|traffic",r"complexity has no cost","I would measure inference latency under production traffic.")],
 "I would choose the complex model simply because it has more features.")
entry(F,0,"core","Calculate separate price/rate and quantity/volume effects and reconcile the explanation to approved budget and actual expense source records.",[
 ("Separates price and volume effects",S+r"|"+C+r"|"+U,r"price effect|price variance|rate variance|unit cost",r"volume effect|quantity effect|volume variance|quantity variance|units purchased",r"all variance is price","I would calculate price variance separately from volume variance."),
 ("Checks underlying expense records",B+r"|"+A,r"actual expenses?|expense variance|expense totals?",r"ledger|invoices?|source records?|approved budget",r"assume the records are correct","I would reconcile actual expenses against invoices and the approved budget.")],
 "I would assign the entire variance to a single guessed reason.")
entry(F,1,"core","Document forecast assumptions and drivers using relevant historical data, and compare scenarios or plausible ranges to reflect uncertain sales.",[
 ("Documents measurable sales drivers",R+r"|"+A,r"forecast assumptions?|forecast drivers?|sales drivers?",r"sales volume|price assumptions?|historical data|baseline period|seasonality",r"leave assumptions undocumented","I would document forecast assumptions using historical data."),
 ("Tests uncertain scenarios",T+r"|"+C,r"forecast scenarios?|sales scenarios?|base case|forecast sensitivity",r"downside|upside|plausible range|uncertain assumptions?",r"only consider the best case","I would compare sales scenarios across downside and upside cases.")],
 "I would use the same fixed forecast no matter what changed.")
entry(F,2,"core","Align reporting periods and cutoff or recognition policies, then reconcile differences to source revenue ledger/invoice records.",[
 ("Aligns period and recognition",C+r"|"+A,r"reporting periods?|monthly reports?|revenue reports?",r"cutoff|cut.off|recognition rules|recognition policies",r"compare different months directly","I would align reporting periods and recognition rules."),
 ("Traces revenue to sources",B,r"revenue differences?|revenue totals?|revenue figures?",r"general ledger|ledger entries?|source records?|invoices?",r"choose whichever report is higher","I would trace revenue differences to ledger entries and invoices.")],
 "I would simply report the higher revenue number.")

# Literal contradictions elsewhere in an answer block that criterion, even
# if an earlier clause contains a superficially acceptable claim.
CASES.extend([
 ((D,3,"core"),"I would split training records from the validation period chronologically. I would fit the scaler on training data only. I fit the scaler on all data.",[0]),
 ((D,1,"strong"),"I would compare several thresholds on a held-out validation set. I tune thresholds on the test set. I would compare the cost of false negatives with false positive costs.",[1]),
 ((D,0,"strong"),"I would compare recent feature distributions against the training baseline. Accuracy alone proves drift.",[]),
 ((D,5,"core"),"Test candidate baseline same holdout confidence interval estimate improvement.",[]),
 ((D,6,"core"),"Feature distributions training baseline monitor labeled performance rollback threshold.",[]),
 ((F,0,"strong"),"I would calculate the price variance separately from the volume variance. Price and volume are the same.",[]),
 ((F,1,"strong"),"I would compare the base scenario with downside and upside cases. I only consider the best case.",[]),
 ((F,4,"core"),"I would calculate present value using the same discount rate for both projects. I sum cash flows without discounting.",[]),
 ((F,2,"partial"),"Align reporting periods cutoff. Reconcile revenue totals general ledger.",[]),
 ((F,6,"core"),"Reconcile revised budget inputs approved assumptions scenario tests revision log.",[]),
])

# Natural spoken paraphrases: affirmative complete methodological claims,
# not isolated matching keywords. Independently authored tests exercise these.
def _spoken(key,idx,*patterns,reject=""):
    rule=RULES[key]["checks"][idx]
    pattern="".join(r"(?=.*\b(?:"+p+r")\b)" for p in patterns)+r".{12,400}"
    rule["pattern"]="(?:"+rule["pattern"]+")|(?:"+pattern+")"
    if reject:rule["reject"]="(?:"+rule.get("reject",r"(?!)")+")|(?:"+reject+")"

_spoken((D,3,"core"),0,r"divide|partition|group|split",r"customer IDs?|user IDs?|patient IDs?|entity IDs?|groups?|customers?",r"one fold|same fold|same split|separate folds|disjoint")
_spoken((D,3,"core"),1,r"scaler|imputer|encoder|preprocessing",r"learns?|fit|fitted|estimates?|computed",r"training (?:rows|samples|records|subset|data|set) (?:alone|only)|only from (?:the )?training")
_spoken((D,1,"partial"),0,r"recall|sensitivity",r"shows?|measures?|tells?|fraction|proportion",r"actual positives?|real (?:rare )?positives?|positive cases?",r"catch|detect|identify|find|captur\w+")
_spoken((D,1,"partial"),1,r"precision",r"tells?|shows?|measures?|fraction|proportion",r"alerts?|predicted positives?|predicted positive cases",r"correct|genuine|true positives?|real")
_spoken((D,1,"strong"),0,r"sweep|try|compare|test|evaluate",r"cutoffs?|thresholds?",r"untouched validation sample|held.out validation (?:set|data|sample)|validation sample")
_spoken((D,1,"strong"),1,r"compare|weigh|balance|account for",r"cost|costs|consequences|impact",r"missed cases?|missed positives?|false negatives?",r"spurious alarms?|false alarms?|false positives?")
_spoken((D,5,"core"),0,r"score|test|evaluate|compare",r"old model and (?:the )?new model|new model and (?:the )?old model|baseline and (?:the )?candidate|both models",r"same independent test set|same unseen test set|same held.out (?:set|data|sample)")
_spoken((D,5,"core"),1,r"bootstrap|resample",r"paired differences?|score differences?|model performance difference",r"confidence interval|uncertainty interval|uncertainty estimate")
_spoken((D,6,"core"),0,r"watch|check|monitor|track",r"feature distributions?|input distributions?|incoming features?",r"shifts?|drift|changes?|weekly|once a week")
_spoken((D,6,"core"),1,r"roll back|rollback|fallback|revert",r"measured false.negative rate|measured false.positive rate|measured precision|measured recall|ground.truth performance",r"exceed\w*|drop\w*|below|above|threshold|bound")
_spoken((D,2,"partial"),1,r"evaluate|test|compare|score",r"both|both models|each model",r"same held.out test set|same validation set|same independent test set|same held.out sample")
_spoken((D,2,"partial"),0,r"compare against|use|compare with",r"production model|existing model|simpler model",reject=r"\b(?:not|never)\s+(?:compare against|compare with|use)\s+(?:the )?(?:current )?production model\b")
_spoken((D,4,"core"),0,r"look at|examine|inspect|check|analyze|analyse",r"minority.class cases|minority class|rare (?:positive )?cases|false negatives?",r"missed|confusion matrix")
_spoken((D,4,"core"),1,r"sweep|vary|test|compare|adjust",r"thresholds?|cutoffs?",r"precision versus recall|precision vs recall|precision and recall|precision.recall")
_spoken((D,3,"strong"),0,r"run|rerun|repeat|re.run",r"evaluation|validation|holdout",r"corrected train.test split|corrected training.validation split|corrected group split|corrected split")
_spoken((D,3,"strong"),1,r"check|confirm|verify|test",r"user IDs?|customer IDs?|entity IDs?|group IDs?",r"disjoint|separate|zero overlap",r"datasets?|splits?|folds?")
_spoken((F,0,"core"),0,r"calculate|quantify|split|separate",r"higher unit prices|price changes?|unit prices?",r"more units|quantity changes?|volume changes?|units purchased")
_spoken((F,0,"core"),1,r"tie|reconcile|trace|compare|verify",r"total|variance|expense difference|overspend",r"invoices?|ledger entries?|source records?",r"approved budget|budget lines?")
_spoken((F,1,"strong"),0,r"change|vary|test|adjust|alter",r"sales assumptions?|forecast assumptions?|unit prices?|sales volume",r"one (?:driver |assumption |variable )?at a time|individually|independently")
_spoken((F,1,"strong"),1,r"compare|evaluate|test|assess",r"pessimistic case|downside case|adverse case",r"central case|base case|baseline scenario",r"optimistic case|upside case")
_spoken((F,2,"partial"),0,r"make sure|confirm|check|align|verify",r"same month|same reporting period|same period",r"same cutoff|same cut.off|same recognition rule|recognition timing")
_spoken((F,2,"partial"),1,r"trace|tie|reconcile|compare",r"amounts?|revenue|revenue totals?|figures",r"original invoices?|source invoices?|source ledger|ledger records?")
_spoken((F,3,"core"),0,r"compare|check|measure|match",r"forecasts?|predictions?|predicted",r"actual results?|actuals|what actually happened|actual figures|actual outcomes")
_spoken((F,3,"core"),1,r"split|break down|separate|decompose",r"units sold|sales volume|quantity|volume",r"selling prices?|pricing|unit prices?|price changes?|timing")
_spoken((F,4,"core"),0,r"discount|discounting|calculate|compute",r"expected flows|cash flows?|future receipts?",r"back to today|present value|present values",r"common rate|same rate|consistent rate|common discount rate|same discount rate")
_spoken((F,4,"core"),1,r"run|test|vary|compare",r"sensitivity cases?|scenarios?|sensitivity analysis",r"amounts? or dates? are different|timing assumptions?|cash.flow amounts?|uncertain dates?|different amounts?")
_spoken((F,5,"core"),0,r"report|state|show|quantify",r"difference|variance|overspend",r"\d[\d,]*(?:\.\d+)? (?:dollars|rupees|pounds|euros|percent|thousand)",r"march|april|may|june|july|august|september|october|november|december|january|february|reporting period|this month")
_spoken((F,5,"core"),1,r"show|report|separate|distinguish|present",r"supported by records|verified amounts?|confirmed amounts?|reconciled amounts?",r"separately|separate|distinct",r"estimates?|unresolved items?|unexplained remainder")
_spoken((F,6,"core"),1,r"stress.test|test|check|verify",r"formula outputs?|formula results?|scenario results?",r"document|record|log",r"changes?|revisions?|review trail")
_spoken((F,1,"partial"),0,r"write down|document|record|list",r"sales volume|units sold|quantity assumptions?",r"average selling price|unit price|selling price")
_spoken((F,1,"partial"),1,r"write down|document|record|note",r"source|source record|source data|origin",r"date|as.of date|when obtained|date obtained",r"assumptions?|inputs?|forecast drivers?")
_spoken((F,1,"strong"),0,r"change|vary|test|adjust|alter",r"one (?:sales |forecast |volume |price )?(?:assumption|driver|variable) at a time",r"effect|impact|forecast|sensitivity")
