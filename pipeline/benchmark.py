"""Frozen multitask evaluation functions with standalone schema constants."""
from collections import Counter
import re
import json
NA = "not stated"
SCHEMA = {'molecular': ('gene', 'alteration', 'result', 'vaf', 'evidence_quote'), 'pathology': ('diagnosis', 'site', 'grade', 'differentiation', 'diagnostic_qualifier', 'evidence_quote'), 'therapy': ('therapy', 'status', 'date', 'evidence_quote'), 'imaging': ('label_as_written', 'location_as_written', 'current_size', 'previous_size', 'measurement_plane', 'comparison_date', 'change', 'change_as_written', 'evidence_quote')}
LIST = {'molecular': 'findings', 'pathology': 'findings', 'therapy': 'findings', 'imaging': 'lesions'}
TASKS = ('molecular', 'pathology', 'therapy', 'imaging')
CATEGORIES = {'result': ('detected', 'indeterminate', 'not detected'), 'status': ('completed', 'held', 'ongoing', 'planned', 'resumed', 'started', 'stopped'), 'change': ('decreased', 'increased', 'new', 'not stated', 'resolved', 'stable')}

def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "duplicate JSON key")
    return obj


def keys(obj, fields):
    require(isinstance(obj, dict) and set(obj) == set(fields), "expected keys " + ", ".join(fields))


def string(value, name):
    require(isinstance(value, str) and value.strip() and value == value.strip()
            and "<|" not in value and "\x00" not in value, f"invalid text in {name}")
    value.encode("utf-8")


def shape(task,answer):
    listing=LIST[task]
    keys(answer,(listing,"overall_assessment") if task=="imaging" else (listing,))
    if task=="imaging": string(answer["overall_assessment"],"overall_assessment")
    require(isinstance(answer[listing],list),"array required")
    for f in answer[listing]:
        keys(f,SCHEMA[task])
        for k,v in f.items():
            string(v,k)
            if k in CATEGORIES: require(v in CATEGORIES[k],k+" category")
    return answer[listing]

def copied(value,text):
    if value==NA: return True
    left=r"(?<!\w)" if value[0].isalnum() else ""
    right=r"(?!\w)" if value[-1].isalnum() else ""
    return bool(re.search(left+re.escape(value)+right,text))

def support(f,text):
    q=f["evidence_quote"]
    if q==NA or q not in text: return False
    return all(copied(v,text if k in {"comparison_date","label_as_written","measurement_plane"} else q)
               for k,v in f.items() if k not in CATEGORIES and k!="evidence_quote")

ANCHOR={"imaging":("location_as_written",),"molecular":("gene","alteration"),
        "pathology":("diagnosis","site"),"therapy":("therapy","status")}

def parse(task,pred):
    if pred["finish"]=="length": return None
    raw=pred["raw"].strip()
    fence=re.fullmatch(r"```(?:json)?\s*(\{.*\})\s*```",raw,re.I|re.S)
    try:
        ans=json.loads(fence[1] if fence else raw,object_pairs_hook=unique_object)
        shape(task,ans)
        return ans
    except (TypeError,ValueError,RecursionError): return None

def counts(ref,pred):
    task=ref["task"]
    gold=ref["answer"][LIST[task]]
    ans=parse(task,pred)
    got=[] if ans is None else ans[LIST[task]]
    fields=SCHEMA[task][:-1]
    def multiset(items,names):
        return Counter(tuple(f[k] for k in names) for f in items)
    supported=[f for f in got if support(f,ref["report"])]
    c=Counter(n=1,invalid=int(ans is None),truncated=int(pred["finish"]=="length"),gold=len(gold),
              predicted=len(got),literal_support=len(supported),empty=int(not gold),
              correct_empty=int(not gold and ans is not None and not got),false_positive_empty=int(not gold and bool(got)))
    for key,names,items in [("detection",ANCHOR[task],got),("strict",fields,got),("supported",fields,supported)]:
        c[key]=sum((multiset(gold,names)&multiset(items,names)).values())
    overall=task!="imaging" or (ans is not None and ans["overall_assessment"]==ref["answer"]["overall_assessment"])
    c["exact"]=int(ans is not None and overall and c["strict"]==len(gold)==len(got))
    return c

def ratio(a,b): return round(a/b,4) if b else None

def summarize(c):
    out=dict(c)
    for metric in ("detection","strict","supported"):
        n=c[metric]
        out[metric+"_precision"]=ratio(n,c["predicted"])
        out[metric+"_recall"]=ratio(n,c["gold"])
        out[metric+"_f1"]=ratio(2*n,c["predicted"]+c["gold"])
    out["exact_rate"]=ratio(c["exact"],c["n"])
    out["empty_accuracy"]=ratio(c["correct_empty"],c["empty"])
    return out

def score(refs,preds):
    require(preds and len({p["model"] for p in preds})==1,"expected one model")
    name=preds[0]["model"]
    only="imaging" if name=="mri100" else name.removeprefix("specialist-") if name.startswith("specialist-") else None
    selected=[r for r in refs if not only or r["task"]==only]
    lookup={r["id"]:r for r in selected}
    require(len(preds)==len(selected)==len(lookup) and {p["id"] for p in preds}==set(lookup),"missing, extra or duplicate predictions")
    out={}
    review=[]
    for task in TASKS:
        counter=Counter()
        for p in preds:
            r=lookup[p["id"]]
            if r["task"]!=task: continue
            c=counts(r,p)
            counter.update(c)
            if not c["exact"] or c["literal_support"]!=c["predicted"]:
                review.append(dict(id=p["id"],**c))
        if counter["n"]: out[task]=summarize(counter)
    return dict(model=name,metrics=out,review=review)
