"""Development data only. Exercise the actual scorer, verifier and CLI."""
import csv
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import imaging_evaluate as runner
from pipeline.imaging_scoring import match_lesions
from pipeline.imaging_verify import check_wording, verify_lesion, verify_quote

FIXTURE = Path(__file__).resolve().parents[1] / "eval/imaging/v1/development.jsonl"


def lesion(site="T8", size="4 mm", label="not stated"):
    return dict(label_as_written=label, location_as_written=site, current_size=size,
                previous_size="not stated", comparison_date="not stated",
                change="not stated", change_as_written="not stated",
                evidence_quote="T8 nodules measure 4 mm and 8 mm.",
                measurement_plane="not stated")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Matching(unittest.TestCase):
    def test_ambiguity_in_both_directions(self):
        two = [lesion(), lesion(size="8 mm")]
        for left, right, pairs in [
            (two, two[::-1], [[0, 0], [0, 1], [1, 0], [1, 1]]),
            (two, [lesion()], [[0, 0], [1, 0]]),
            ([lesion()], two, [[0, 0], [0, 1]]),
        ]:
            with self.subTest(pairs=pairs):
                result = match_lesions(left, right)
                self.assertEqual(result["matches"], [])
                self.assertEqual(result["ambiguous_pairs"], pairs)
                self.assertEqual(result["unmatched_reference"], list(range(len(left))))
                self.assertEqual(result["unmatched_prediction"], list(range(len(right))))

    def test_conflicts_and_missing_keys(self):
        for left, right in [
            ([lesion("T1")], [lesion("T10")]),
            ([lesion("left"), lesion("left")], [lesion("right")]),
            ([lesion("not stated")]*2, [lesion("not stated")]),
            ([lesion(label="A"), lesion(label="B")], [lesion(label="C")]),
            ([lesion(label="A")], [lesion("T9", label="A")]),
        ]:
            result = match_lesions(left, right)
            self.assertEqual(result["matches"], [])
            self.assertEqual(result["ambiguous_pairs"], [])

    def test_label_first_and_duplicate_exclusion(self):
        a, b = lesion(label="A"), lesion()
        result = match_lesions([a, b], [b, a, a])
        self.assertEqual(result["matches"], [(0, 1), (1, 0)])
        self.assertEqual(result["ambiguous_pairs"], [])
        self.assertEqual(result["unmatched_prediction"], [2])


class Verification(unittest.TestCase):
    def test_clipped_measurement_is_not_evidence(self):
        for quote, value, text in [
            ("4 mm", "4 mm", "T8 nodule 14 mm."),
            ("5 mm", "5 mm", "T8 nodule 8 × 5 mm."),
            ("T8 nodule 8 mm", "8 mm", "T8 nodule 8 mm x 5 mm."),
            ("2 cm", "2 cm", "T8 nodule 1.2 cm."),
        ]:
            with self.subTest(text=text):
                checks = verify_lesion(dict(lesion(size=value), evidence_quote=quote), text)
                self.assertEqual(checks["evidence_quote"], "truncated_measurement")
                self.assertEqual(checks["current_size"], "truncated_measurement")

    def test_full_measurements_and_repeated_quotes(self):
        self.assertEqual(verify_quote("4 mm", "14 mm then 4 mm."), "ok")
        self.assertEqual(verify_quote("not stated", "Not stated."), "no_quote")
        text = "T8 nodule 8 × 5 mm."
        for value, expected in [
            ("8x5 mm", "text_match"), ("5 mm", "value_not_in_quote"),
            ("8 mm", "value_not_in_quote"), ("5 × 8 mm", "value_not_in_quote"),
            ("8 × 5 cm", "value_not_in_quote"), ("8", "review_format"),
            ("not stated", "not_stated"),
        ]:
            checks = verify_lesion(dict(lesion(size=value), evidence_quote=text), text)
            self.assertEqual(checks["current_size"], expected)

    def test_literal_wording(self):
        self.assertEqual(check_wording("stable", "unstable"), "wording_not_found")
        self.assertEqual(check_wording("stable", "STABLE."), "text_match")
        self.assertEqual(check_wording("a.b", "axb"), "wording_not_found")
        self.assertEqual(check_wording("not stated", "stable"), "not_stated")


class Evaluation(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / "output"

    def write(self, name, rows):
        path = self.root / name
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return path

    def run_cli(self, refs, *preds):
        args = ["--reference", str(refs), "--predictions", *map(str, preds),
                "--output", str(self.output)]
        with patch.object(runner, "evaluate_model", wraps=runner.evaluate_model) as calls:
            with redirect_stdout(StringIO()):
                runner.main(args)
            self.assertEqual(calls.call_count, len(preds))

    def test_ambiguity_export(self):
        answer = dict(lesions=[lesion(), lesion(size="8 mm")], overall_assessment="not stated")
        text = answer["lesions"][0]["evidence_quote"]
        refs = self.write("refs", [dict(report=text, patient_id="demo", visit=1, answer=answer)])
        pred = self.write("pred", [dict(report=text, model="demo", finish="stop", raw=json.dumps(answer))])
        self.run_cli(refs, pred)
        row, = read_csv(self.output / "model_comparison.csv")
        self.assertEqual([row[k] for k in ("tp", "fp", "fn")], ["0", "2", "2"])
        self.assertEqual([row[k] for k in ("ambiguous_reports", "ambiguous_references",
                                          "ambiguous_predictions")], ["1", "2", "2"])
        reviews = read_csv(self.output / "disagreements.csv")
        self.assertEqual(len(reviews), 4)
        self.assertTrue(all(r["candidate_indices"] == "[0, 1]" for r in reviews))
        self.assertEqual(len(read_csv(self.output / "verification.csv")), 2)

    def test_development_and_positive_control(self):
        cases = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
        # Several engineered cases reuse a sentence. Keep the actual text for verification.
        for n, case in enumerate(cases):
            case["report"] = f"SYN-{n:02d}\n{case['report']}"
        refs = self.write("refs", [dict(report=c["report"], patient_id="demo", visit=c["case"],
                                       answer=c["reference"]) for c in cases])
        pred = self.write("pred", [dict(report=c["report"], raw=c["raw"], model="fixture",
                                       finish="stop") for c in reversed(cases)])
        control = self.write("control", [dict(report=c["report"], raw=json.dumps(c["reference"]),
                                             model="copy", finish="stop") for c in cases])
        self.run_cli(refs, pred, control)
        row, positive = read_csv(self.output / "model_comparison.csv")
        self.assertEqual((row["parsed"], row["reports"], row["swaps"]), ("7", "8", "1"))
        self.assertAlmostEqual(float(row["f1"]), 14 / 17)
        self.assertEqual(float(positive["exact_report_rate"]), 1)
        for key, expected in [("evidence_quote", (8, 9)), ("current_size", (8, 9)),
                              ("previous_size", (4, 5)), ("change_as_written", (7, 9))]:
            self.assertEqual((int(row[key+"_supported"]), int(row[key+"_checked"])), expected)
        records = [json.loads(line) for line in (self.output / "report_scores.jsonl").read_text().splitlines()]
        self.assertEqual(len(records), 16)
        for case, record in zip(cases, records[:8], strict=True):
            self.assertEqual(record["visit"], case["case"])
            if record["parsed"]:
                self.assertEqual([record[k] for k in ("tp", "fp", "fn")], case["expected_counts"])
            else:
                self.assertIsNone(record["verification"])
                self.assertIsNone(case["expected_counts"])
        checks = {(r["visit"], r["prediction_index"]): r for r in
                  read_csv(self.output / "verification.csv") if r["model"] == "fixture"}
        self.assertEqual(len(checks), 9)
        self.assertEqual(checks["reversed", "0"]["reference_index"], "1")
        self.assertEqual(checks["extra", "1"]["reference_index"], "")
        self.assertEqual(checks["extra", "1"]["evidence_quote"], "quote_not_found")
        self.assertEqual(checks["duplicate", "1"]["evidence_quote"], "ok")
        self.assertEqual(checks["inferred", "0"]["change_as_written"], "wording_not_found")
        for field in ("current_size", "previous_size"):
            self.assertEqual(checks["swapped", "0"][field], "text_match")
        self.assertEqual(len(read_csv(self.output / "field_comparison.csv")), 20)
        self.assertEqual(len(read_csv(self.output / "disagreements.csv")), 8)

    def test_parse_failure_no_denominator(self):
        refs = self.write("refs", [dict(report="a", patient_id="demo", visit=1,
                                       answer=dict(lesions=[], overall_assessment="not stated"))])
        pred = self.write("pred", [dict(report="a", model="demo", finish="length", raw="{")])
        self.run_cli(refs, pred)
        row, = read_csv(self.output / "model_comparison.csv")
        self.assertEqual((row["truncated"], row["correct_negatives"]), ("1", "0"))
        self.assertEqual((row["f1"], row["current_size_support_rate"]), ("", ""))
        self.assertEqual(read_csv(self.output / "verification.csv"), [])
        self.assertEqual(read_csv(self.output / "disagreements.csv")[0]["status"], "parse_failure")
