"""Build fixed article practice plans with frozen reference rubrics."""
from copy import deepcopy
from app.modules.evaluation.article_reference_rules import PLANS
from app.modules.evaluation.extended_reference import attach,valid_spec,VERSION

def _spec(plan, prompt):
    _,a,b=prompt
    cards=[plan["cards"][a],plan["cards"][b]]
    spec={"checks":[{k:c[k] for k in ("label","pattern","reject","allow_negation") if k in c} for c in cards],
          "outline":" ".join(c["outline"] for c in cards)}
    if not valid_spec(spec):raise ValueError("Invalid article reference specification")
    return spec

def fixture_specs(slug):
    plan=PLANS[slug]
    for prompt in (*plan["main"],*(p for pair in plan["probes"] for p in pair)):
        _,a,b=prompt
        yield prompt[0],_spec(plan,prompt),[plan["cards"][a]["example"],plan["cards"][b]["example"]]

def article_questions(slug,full=False):
    from app.modules.interviews.guest_content import ARTICLES
    plan=PLANS[slug]
    key_prefix="article-"+slug
    result=[]
    for i,prompt in enumerate(plan["main"][:7 if full else 3]):
        q={"text":prompt[0],"source":"reference" if i<3 else "practice","kind":"core","checks":[]}
        attach(q,(key_prefix,i,"core"),_spec(plan,prompt))
        result.append(q)
        if full and i<5:
            partial,strong=plan["probes"][i]
            result.append({"text":partial[0],"source":"follow-up","kind":"follow-up","checks":[],
                           "parent_index":len(result)-1,"probe_partial":partial[0],"probe_strong":strong[0],
                           "guidance":"Answer the follow-up directly with concrete reference evidence.",
                           "probe_rubrics":{variant:{"key":[key_prefix,i,variant],"spec":_spec(plan,branch),"version":VERSION}
                                            for variant,branch in (("partial",partial),("strong",strong))}})
    if full:
        title=ARTICLES[slug][0]
        result.extend([
            {"text":f"Before we finish, which point from {title} would you most like to practise again? Why?",
             "source":"closing","kind":"closing","checks":[],"guidance":"Choose one concrete learning point for your next practice."},
            {"text":"What final point from this practice will you apply in your next interview?",
             "source":"closing","kind":"closing","checks":[],"guidance":"Summarize one realistic next action."}
        ])
    assert len(result)==(14 if full else 3)
    return result
