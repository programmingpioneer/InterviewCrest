"""Frontend spoken-answer rubric additions. Require affirmative evidence, not exact wording."""
import copy

VERSION = "frontend-spoken-v3"
# Natural interview answers may be in first, second or third person.
ACTION = r"\b(?:I|we|you|they|the user|the form data|the inputs?|the values)\s+(?:would|could|should|will|can|must|need to)\b|\bI['’]d\b|^(?:then\s+)?(?:check|test|inspect|verify|examine|press|listen|preserve|keep|show|throttle|navigate)\b"

def claim(*parts):
    return "^"+"".join("(?=.*(?:"+part+"))" for part in (ACTION,*parts))+r".{9,400}$"

def revised(key,spec):
    if key[0]!="frontend":
        return spec
    spec=copy.deepcopy(spec)
    checks=spec["checks"]
    def allow(index,*parts,label=None,negation=None,reject=None):
        rule=checks[index]
        rule["pattern"]="(?:"+rule["pattern"]+")|(?:"+claim(*parts)+")"
        if label: rule["label"]=label
        if negation: rule["allow_negation"]=negation
        if reject: rule["reject"]= "|".join(x for x in (rule.get("reject"),reject) if x)
    slot=key[1:]
    if slot==(1,"partial"):
        allow(0,r"\b(?:throttl\w*|delay\w*|simulat\w*)\b",r"\bnetwork\b",r"\b(?:first|initial|older)\b",r"\b(?:second|newer|latest)\b")
        allow(1,r"\b(?:first|initial|older|delayed)\b",r"\brequest\b",r"\b(?:newer|second|latest)\b",r"\b(?:returns? first|arrives? first|finally completes?|finally returns?|later|after)\b")
    elif slot==(2,"strong"):
        allow(0,r"\b(?:press|activate|trigger)\b",r"\b(?:Enter|Space|spacebar)\b",r"\b(?:Tab|focus|button|toggle|control)\b")
        allow(1,r"\b(?:listen\w*|check|verify|confirm)\b",r"\bscreen[- ]reader\b",r"\b(?:announce\w*|state change|muted|unmuted)\b")
    elif slot==(3,"core"):
        allow(1,r"\b(?:inspect|check|verify|use|ensure)\b",r"\b(?:semantic (?:HTML )?(?:trigger|button)|aria[- ]expanded|button element)\b",r"\b(?:menu|visibility|trigger|open|expanded)\b")
    elif slot==(3,"partial"):
        allow(1,r"\b(?:inspect|check|verify)\b",r"\b(?:semantic (?:HTML )?(?:button|trigger)|native button|button element)\b",label="Inspect trigger structure or handler")
        spec["outline"]="Reproduce the keyboard failure and inspect whether the trigger is a semantic button or has working keyboard handlers."
    elif slot==(4,"core"):
        allow(0,r"\b(?:inspect|measure|profile|check|trace)\b",r"\b(?:network panel|performance panel|developer tools|profil\w*)\b",r"\b(?:payload size|load time|latency|requests|rendering)\b")
        allow(1,r"\b(?:inspect|check|look for|verify|identify|profile)\b",r"\b(?:unoptimized images|large data sets?|large datasets?|large payloads?|concurrent requests|long tasks|repeated render\w*)\b",label="Identify a plausible bottleneck")
        spec["outline"]="Measure the slow interaction and investigate plausible rendering, payload or network bottlenecks."
    elif slot==(4,"partial"):
        allow(0,r"\b(?:check|verify|inspect|measure|confirm\w*)\b",r"\b(?:pagination|lazy loading|endless scroll|infinite scroll|render\w*)\b",r"\b(?:initial (?:page )?load|while scrolling|during scrolling|on scroll|subsequent)\b",label="Loading-stage assumption")
        allow(1,r"\b(?:check|verify|inspect|measure|confirm\w*)\b",r"\b(?:fetches|requests|network)\b",r"\b(?:subsequent|scroll\w*|initial|duplicate|repeated|latency|size)\b")
        spec["outline"]="Distinguish initial loading or rendering from network requests triggered during scrolling."
    elif slot==(5,"core"):
        # Only the specific positive invariant about preventing loss is exempt.
        safe=r"\b(?:doesn't|does not|don't|do not|won't|will not)\s+lose\s+(?:their |the |any )?(?:progress|data|inputs?|values)\b"
        allow(0,r"\b(?:form data|entered data|form values|inputs?|fields)\b",r"\b(?:remain(?:s)? intact|stay intact|keep|preserve|retain)\b",r"\b(?:error|fail\w*|retry|submit again)\b",negation=safe)
        allow(1,r"\b(?:error message|contextual error|inline error)\b",r"\b(?:instructions|resolve|retry|submit again|try again|screen reader|focus)\b",r"\b(?:see|show|display|provide|announce)\b",negation=safe)
    return spec
