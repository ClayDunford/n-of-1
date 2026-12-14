from collections import defaultdict, Counter

from pipeline.imaging_verify import norm, size_key
from pipeline.imaging import LesionMention

SIZES = ("current_size", "previous_size")

def normalize_location(location):
    value = norm(location or "")

    if value in ("", "not stated"):
        return None
    return value

def group_indices(lesions, indices, field):
    groups = defaultdict(list)
    for i in sorted(indices):
        key = normalize_location(lesions[i][field])
        if key is not None:
            groups[key].append(i)
    return groups

def ambiguous_pairs(reference, prediction, refs, preds):
    candidates = []

    for i in sorted(refs):
        for j in sorted(preds):
            shared = False
            for field in (
                "label_as_written",
                "location_as_written"
            ):
                a = normalize_location(
                    reference[i][field]
                )
                b = normalize_location(
                    prediction[j][field]
                )

                if a is None or b is None:
                    continue

                if a != b:
                    break

                shared = True
            else:
                if shared:
                    candidates.append([i, j])
    per_ref = Counter(
        i for i, j in candidates
    )

    per_pred = Counter(
        j for i, j in candidates
    )
    return [
        [i, j]
        for i, j in candidates
        if per_ref[i] > 1 or per_pred[j] > 1
    ]

def match_lesions(reference, prediction):
    matches = []
    refs = set(range(len(reference)))
    preds = set(range(len(prediction)))

    eligible = {
        j for j, lesion in enumerate(prediction)
        if lesion not in prediction[:j]
    }

    label = "label_as_written"
    location = "location_as_written"

    for field, other in [
        (label, location),
        (location, label)
    ]:
        left = group_indices(reference, refs, field)
        right = group_indices(prediction, preds & eligible, field)
        for key, ref_indices in left.items():
            pred_indices = right.get(key, [])
            if len(ref_indices) != 1 or len(pred_indices) != 1:
                continue
            i = ref_indices[0]
            j = pred_indices[0]

            a = normalize_location(reference[i][other])
            b = normalize_location(prediction[j][other])

            if a and b and a != b:
                continue
            matches.append((i, j))

            refs.remove(i)
            preds.remove(j)
    return {
        "matches": sorted(matches),
        "unmatched_reference": sorted(refs),
        "unmatched_prediction": sorted(preds),
        "ambiguous_pairs": ambiguous_pairs(
            reference,
            prediction,
            refs,
            preds & eligible
        ),
    }
def score_field(field, ref, pred):
    if norm(ref) == "not stated":
        if norm(pred) == "not stated":
            return "correct_abstention"
        return "extra_value"
    if norm(pred) == "not stated":
        return "omission"
    key = size_key if field in SIZES else norm

    if key(ref) == key(pred):
        return "correct"

    return "wrong_value"

def score_lesion(reference, prediction):
    fields = {}
    for field in LesionMention.model_fields:
        ref = reference[field]
        pred = prediction[field]

        fields[field] = {
            "reference": ref,
            "prediction": pred,
            "status": score_field(field, ref, pred),
            "exact": ref == pred,
        }
    current = reference["current_size"]
    previous = reference["previous_size"]
    both_stated = all(
        norm(v) not in ("", "not stated")
        for v in (current, previous)
    )

    swap_eligible = (
            both_stated
            and size_key(current) != size_key(previous)
    )

    sizes_swapped = (
            swap_eligible
            and size_key(prediction["current_size"]) == size_key(previous)
            and size_key(prediction["previous_size"]) == size_key(current)
    )

    return {
        "fields": fields,
        "swap_eligible": swap_eligible,
        "sizes_swapped": sizes_swapped,
    }

def score_report(reference, prediction):
    if prediction is None:
        return {
            "parsed": False,
            "exact_report": False
        }
    refs = reference["lesions"]
    preds = prediction["lesions"]
    alignment = match_lesions(refs, preds)

    scored = []
    for i,j in alignment["matches"]:
        result = score_lesion(refs[i], preds[j])
        scored.append({
            "reference_index":i,
            "prediction_index":j,
            **result
        })
    tp = len(scored)
    fp = len(alignment["unmatched_prediction"])
    fn = len(alignment["unmatched_reference"])

    ref = reference["overall_assessment"]
    pred = prediction["overall_assessment"]
    assessment = {
        "reference": ref,
        "prediction": pred,
        "status": score_field(
            "overall_assessment", ref, pred
        ),
        "exact": ref == pred
    }
    exact_report = (
        fp == 0
        and fn == 0
        and ref == pred
        and all(
            refs[i] == preds[j]
            for i, j in alignment["matches"]
        )
    )

    return {
        "parsed": True,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "correct_negative": not refs and not preds,
        "lesions": scored,
        "ambiguous_pairs": alignment["ambiguous_pairs"],
        "unmatched_reference": alignment["unmatched_reference"],
        "unmatched_prediction": alignment["unmatched_prediction"],
        "overall_assessment": assessment,
        "exact_report": exact_report
    }

def rate(n, d):
    if d:
        return n / d
    return None

def summarize_field(scores):
    counts = Counter(s["status"] for s in scores)

    stated = (
        counts["correct"]
        + counts["wrong_value"]
        + counts["omission"]
    )

    unstated = (
        counts["correct_abstention"]
        + counts["extra_value"]
    )

    return {
        "counts": dict(counts),
        "stated": stated,
        "unstated": unstated,
        "stated_accuracy": rate(
            counts["correct"], stated
        ),
        "extra_value_rate": rate(
            counts["extra_value"], unstated
        ),
        "exact_rate": rate(
            sum(s["exact"] for s in scores),
            len(scores)
        ),
    }

def summarize_scores(results):
    results = list(results)

    valid = [
        r for r in results
        if r["parsed"]
    ]
    lesions = []

    for r in valid:
        for lesion in r["lesions"]:
            lesions.append(lesion)
    tp = sum(r["tp"] for r in valid)
    fp = sum(r["fp"] for r in valid)
    fn = sum(r["fn"] for r in valid)

    eligible = sum(
        lesion["swap_eligible"]
        for lesion in lesions
    )

    swaps = sum(
        lesion["sizes_swapped"]
        for lesion in lesions
    )

    fields = {}

    for name in LesionMention.model_fields:
        scores = [
            lesion["fields"][name]
            for lesion in lesions
        ]

        fields[name] = summarize_field(scores)
    return {
        "reports": len(results),
        "parsed": len(valid),

        "parse_rate": rate(
            len(valid), len(results)
        ),

        "exact_report_rate": rate(
            sum(r["exact_report"] for r in results),
            len(results)
        ),

        "correct_negatives": sum(
            r["correct_negative"] for r in valid
        ),

        "tp": tp,
        "fp": fp,
        "fn": fn,

        "precision": rate(tp, tp + fp),
        "recall": rate(tp, tp + fn),
        "f1": rate(2 * tp, 2 * tp + fp + fn),

        "swaps": swaps,
        "swap_eligible": eligible,
        "swap_rate": rate(swaps, eligible),

        "fields": fields,

        "overall_assessment": summarize_field([
            r["overall_assessment"]
            for r in valid
        ]),
    }