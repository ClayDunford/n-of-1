import sqlite3
import unittest

from scripts import molecular_graph
from scripts.tert_evidence import compare, promoter_calls


class PromoterEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(molecular_graph.SCHEMA.read_text())
        molecular_graph.public_graph(self.db)

    def test_public_snapshot(self):
        rows = promoter_calls(self.db)
        self.assertEqual(len(rows), 4)
        self.assertEqual(len({r["patient_key"] for r in rows}), 3)
        self.assertEqual(len({(r["study"], r["patient_key"]) for r in rows}), 4)
        hits = [r for r in rows if r["alt"] == "A"]
        self.assertEqual(sorted(int(r["age_at_dx"]) for r in hits), [47, 61])
        self.assertEqual({r["histology"] for r in hits}, {"CPP"})
        self.assertEqual(sum(r["any_acpp"] for r in hits), 1)
        self.assertEqual(compare(self.db)["G>A (histology, samples, linked IDs)"], [("CPP", 2, 2)])

    def test_other_study_cannot_relabel_the_sample(self):
        row = next(r for r in promoter_calls(self.db) if r["alt"] == "A" and not r["any_acpp"])
        self.db.execute("""
            INSERT INTO sample
            SELECT 'other_study', sample, patient_key, 'ACPP', NULL, NULL, 'clinical'
            FROM mutation JOIN sample USING(study, sample) WHERE call_id=?
        """, (row["call_id"],))
        matches = [r for r in promoter_calls(self.db) if r["call_id"] == row["call_id"]]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["histology"], "CPP")
        self.assertEqual(matches[0]["any_acpp"], 1)
