"""Replay the training intake offline using the original row and overlap checks."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data/synthetic"
PROMPTS = json.loads((HERE / "instructions.json").read_text())
SCHEMA = {
    "molecular": [
        "gene",
        "alteration",
        "result",
        "vaf",
        "evidence_quote"
    ],
    "pathology": [
        "diagnosis",
        "site",
        "grade",
        "differentiation",
        "diagnostic_qualifier",
        "evidence_quote"
    ],
    "therapy": [
        "therapy",
        "status",
        "date",
        "evidence_quote"
    ],
    "imaging": [
        "label_as_written",
        "location_as_written",
        "current_size",
        "previous_size",
        "measurement_plane",
        "comparison_date",
        "change",
        "change_as_written",
        "evidence_quote"
    ]
}
ENUM = {
    "result": ("detected", "not detected", "indeterminate"),
    "status": ("planned", "started", "ongoing", "held", "resumed", "stopped", "completed"),
}
NA = "not stated"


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


CATEGORIES = dict(ENUM, change={"new","increased","decreased","stable","resolved",NA})
LIST = {task: "lesions" if task == "imaging" else "findings" for task in SCHEMA}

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

def validate_row(row,task,rid):
    keys(row,("id","task","report","answer"))
    require(row["id"]==rid and row["task"]==task,"ID or task mismatch")
    text=row["report"]
    string(text,"report")
    require(45<=len(text.split())<=160,"report word count")
    require(not re.search(r"\S+@\S+|https?://|(?:train|eval)_(?:therapy|imaging|pathology|molecular)_",text,re.I),"unexpected identifier")
    answer=row["answer"]
    items=shape(task,answer)
    require(len(items)<=3,"over three findings")
    if task=="imaging":
        require(copied(answer["overall_assessment"],text),"unsupported assessment")
    ordered=[]
    for f in items:
        require(f not in ordered,"duplicate finding")
        require(support(f,text) and len(f["evidence_quote"].split())<=60,"unsupported copied field or quote")
        if task=="imaging":
            require((f["change"]==NA)==(f["change_as_written"]==NA),"change mismatch")
        else:
            require(f[SCHEMA[task][0]]!=NA,"missing finding name")
        ordered.append({k:f[k] for k in SCHEMA[task]})
    answer={LIST[task]:ordered}
    if task=="imaging": answer["overall_assessment"]=row["answer"]["overall_assessment"]
    return dict(row,answer=answer,system=PROMPTS[task])

def overlap(groups):
    # 5-word shingle inverted index. Compare after normalizing numeric runs too.
    seen,shingles,index={}, {},defaultdict(list)
    errors=[]
    for split,rows in groups.items():
        for row in rows:
            rid=row["id"]
            text=" ".join(re.findall(r"\w+",row["report"].casefold()))
            if text in seen: errors.append(f"duplicate {rid} and {seen[text]}")
            seen[text]=rid
            words=re.sub(r"\d+","#",text).split()
            grams=set(zip(*(words[i:] for i in range(5))))
            counts=Counter(prev for g in grams for prev in index[g])
            for prev,n in counts.items():
                if split=="existing": continue
                j=n/(len(grams)+shingles[prev]-n)
                if j>=.35: errors.append(f"near-duplicate {rid} and {prev} ({j:.2f})")
            shingles[rid]=len(grams)
            for g in grams: index[g].append(rid)
    require(not errors,"\n".join(errors[:20]))

def build():
    """Read consolidated JSONL in task, batch, row order. Return the frozen splits."""
    starter = json.loads((HERE / "starter.json").read_text())
    require(Counter(r["task"] for r in starter) == {t:48 for t in SCHEMA}, "starter counts")
    lines = (HERE / "batches.jsonl").read_text().splitlines()
    require(len(lines) == 2040, "expected 204 batches")
    dev, selected, extra = [], [], []
    for index, task in enumerate(SCHEMA):
        for batch in range(1, 52):
            start = index * 510 + (batch - 1) * 10
            rows = []
            for i, line in enumerate(lines[start:start+10], 1):
                rid = f"train_{task}_{batch:03}_{i:02}"
                raw = json.loads(line, object_pairs_hook=unique_object)
                rows.append(validate_row(raw, task, rid))
            counts = Counter(min(2, len(r["answer"][LIST[task]])) for r in rows)
            require(all(counts[k] >= 2 for k in range(3)), "unbalanced batch")
            if task == "pathology":
                require(sum("final diagnosis" in r["report"].lower() for r in rows) <= 3,
                        "heading shortcut")
            if batch == 1:
                dev.extend(rows)
            else:
                for i, row in enumerate(rows):
                    destination = selected if (batch - 2)*10 + i < 452 else extra
                    destination.append(row)
    return starter + selected, dev, extra


def audit():
    train, dev, extra = build()
    test = json.loads((DATA / "inputs.json").read_text())
    require(all(set(r) == {"id","task","report","system"} for r in test), "test label leak")
    groups = {"existing":train[:192], "development":dev, "expanded":train[192:]+extra, "test":test}
    ids = [r["id"] for group in groups.values() for r in group]
    require(len(ids) == len(set(ids)), "ID collision")
    overlap(groups)
    payload = json.dumps(train, ensure_ascii=False, indent=1).encode()
    require(payload == (DATA / "train.json").read_bytes(), "training file mismatch")
    return train, dev, extra, test


if __name__ == "__main__":
    splits = audit()
    print("Training file reproduced byte for byte.")
    print(dict(zip(["train", "dev", "additional candidates", "test"], map(len, splits))))
