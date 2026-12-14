import json
import csv
import argparse
from pathlib import Path
from pipeline.engine import parse
from pipeline.imaging import ImagingAnswer
from pipeline.imaging_scoring import (
    score_report,
    summarize_scores,
    rate
)
from pipeline.imaging_verify import verify

STATUSES = (
    "correct",
    "wrong_value",
    "omission",
    "correct_abstention",
    "extra_value",
)
REVIEW_COLUMNS = (
    "model",
    "patient_id",
    "visit",
    "finish",
    "reference_index",
    "prediction_index",
    "candidate_indices",
    "field",
    "status",
    "reference",
    "prediction",
    "sizes_swapped",
)
VERIFICATION_COLUMNS = (
    "model", "patient_id", "visit", "prediction_index", "reference_index",
    "evidence_quote", "current_size", "previous_size", "change_as_written",
)


def load_by_report(path):
    rows = {}

    with Path(path).open(encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            row = json.loads(line)
            text = row["report"]
            if text in rows:
                raise ValueError(
                    f"{path}, line {n}: duplicate report"
                )
            rows[text] = row
    if not rows:
        raise ValueError(f"{path} is empty")
    return rows

def audit_summary(results):
    valid = [
        r for r in results
        if r["parsed"]
    ]

    checks = [
        check
        for r in valid
        for check in r["verification"]
    ]
    out = {
        "ambiguous_reports": sum(
            bool(r["ambiguous_pairs"])
            for r in valid
        ),
        "ambiguous_references": sum(
            len({i for i, j in r["ambiguous_pairs"]})
            for r in valid
        ),
        "ambiguous_predictions": sum(
            len({j for i, j in r["ambiguous_pairs"]})
            for r in valid
        ),
    }
    for field, passing in [
        ("evidence_quote", "ok"),
        ("current_size", "text_match"),
        ("previous_size", "text_match"),
        ("change_as_written", "text_match"),
    ]:
        statuses = [
            check[field]
            for check in checks
            if check[field] != "not_stated"
        ]

        supported = statuses.count(passing)

        out[field + "_checked"] = len(statuses)
        out[field + "_supported"] = supported
        out[field + "_support_rate"] = rate(
            supported, len(statuses)
        )

    return out

def evaluate_model(refs, path):
    preds = load_by_report(path)
    missing = refs.keys() - preds.keys()
    extra = preds.keys() - refs.keys()
    if missing or extra:
        raise ValueError(
            f"{path}: {len(missing)} missing, "
            f"{len(extra)} extra"
        )
    models = {
        p["model"] for p in preds.values()
    }

    if len(models) != 1:
        raise ValueError(
            f"{path}: expected one model"
        )

    results = []
    for text, ref in refs.items():
        pred = preds[text]
        parsed = parse(pred["raw"], ImagingAnswer)
        answer = None
        if parsed is not None:
            answer = parsed.model_dump()
        score = score_report(ref["answer"], answer)
        if answer is not None:
            checks = verify(answer, text)
            score["verification"] = checks["lesions"]
        else:
            score["verification"] = None
        results.append({
            "patient_id": ref["patient_id"],
            "visit": ref["visit"],
            "finish": pred["finish"],
            **score
        })
    summary = summarize_scores(results)
    summary.update(audit_summary(results))
    summary["truncated"] = sum(
        r["finish"] == "length"
        for r in results
    )
    return {
        "model": models.pop(),
        "summary": summary,
        "results": results,
    }

def write_csv(path, rows, columns):
    with path.open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=columns
        )
        writer.writeheader()
        writer.writerows(rows)

def field_rows(model, summary):
    fields = {
        **summary["fields"],
        "overall_assessment":
            summary["overall_assessment"]
    }

    for name, metrics in fields.items():
        row = {
            "model": model,
            "field": name
        }

        for key, value in metrics.items():
            if key != "counts":
                row[key] = value

        for status in STATUSES:
            row[status] = metrics["counts"].get(
                status, 0
            )

        yield row
def review_values(score):
    status = score["status"]

    if status in (
        "correct", "correct_abstention"
    ):
        status = "normalized_match"

    return {
        "status": status,
        "reference": score["reference"],
        "prediction": score["prediction"],
    }

def review_rows(model, report):
    base = {
        "model": model,
        "patient_id": report["patient_id"],
        "visit": report["visit"],
        "finish": report["finish"],
    }
    if not report["parsed"]:
        yield {
            **base,
            "status": "parse_failure"
        }
        return

    if report["finish"] == "length":
        yield {
            **base,
            "status": "truncated"
        }
    for i in report["unmatched_reference"]:
        yield {
            **base,
            "status": "unmatched_reference",
            "reference_index": i,
            "candidate_indices": [b for a, b in report["ambiguous_pairs"] if a == i] or "",
        }

    for j in report["unmatched_prediction"]:
        yield {
            **base,
            "status": "unmatched_prediction",
            "prediction_index": j,
            "candidate_indices": [a for a, b in report["ambiguous_pairs"] if b == j] or "",
        }
    assessment = report["overall_assessment"]

    if not assessment["exact"]:
        yield {
            **base,
            "field": "overall_assessment",
            **review_values(assessment),
        }
    for lesion in report["lesions"]:
        for name, score in lesion["fields"].items():
            if not score["exact"]:
                yield {
                    **base,
                    "reference_index": lesion["reference_index"],
                    "prediction_index": lesion["prediction_index"],
                    "field": name,
                    "sizes_swapped": lesion["sizes_swapped"],
                    **review_values(score),
                }

def verification_table(model, report):
    """Keep checks in prediction order, including unmatched and duplicate predictions."""
    if not report["parsed"]:
        return
    matched = {
        lesion["prediction_index"]: lesion["reference_index"]
        for lesion in report["lesions"]
    }
    for j, checks in enumerate(report["verification"]):
        yield {
            "model": model,
            "patient_id": report["patient_id"],
            "visit": report["visit"],
            "prediction_index": j,
            "reference_index": matched.get(j),
            **checks,
        }


def write_results(evaluations, output):
    evaluations = list(evaluations)

    names = [
        e["model"] for e in evaluations
    ]

    if not names:
        raise ValueError("Expected at least one evaluation")

    if len(names) != len(set(names)):
        raise ValueError("Model names must be unique")

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    models = []
    fields = []
    reviews = []
    verification_rows = []
    with (output / "report_scores.jsonl").open(
        "w", encoding="utf-8"
    ) as f:
        for evaluation in evaluations:
            model = evaluation["model"]
            summary = evaluation["summary"]
            row = {"model": model}
            for key, value in summary.items():
                if key not in ("fields", "overall_assessment"):
                    row[key] = value
            models.append(row)
            fields.extend(
                field_rows(model, summary)
            )
            for report in evaluation["results"]:
                record = {
                    "model": model,
                    **report
                }

                f.write(
                    json.dumps(
                        record, ensure_ascii=False
                    ) + "\n"
                )

                reviews.extend(
                    review_rows(model, report)
                )
                verification_rows.extend(verification_table(model, report))
    write_csv(output / "verification.csv", verification_rows, VERIFICATION_COLUMNS)
    write_csv(
        output / "model_comparison.csv",
        models,
        list(models[0])
    )
    write_csv(
        output / "field_comparison.csv",
        fields,
        list(fields[0])
    )
    write_csv(
        output / "disagreements.csv",
        reviews,
        REVIEW_COLUMNS
    )

def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Score saved MRI extractions against "
            "a reference file."
        )
    )
    parser.add_argument(
        "--reference",
        type=Path,
        required=True,
        help="JSONL file with reference answers"
    )
    parser.add_argument(
        "--predictions",
        type=Path,
        nargs="+",
        required=True,
        help="One JSONL file per model"
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Directory for the five result files"
    )
    args = parser.parse_args(argv)
    try:
        refs = load_by_report(args.reference)

        evaluations = [
            evaluate_model(refs, path)
            for path in args.predictions
        ]

        write_results(evaluations, args.output)

    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print(
        f"Scored {len(evaluations)} model(s) "
        f"on {len(refs)} reports each."
    )

    print(f"Results saved to {args.output}")



if __name__ == "__main__":
    main()
