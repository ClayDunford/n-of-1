import unittest

from scripts.evidence_graph import evidence, new_graph


class IntegratedEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.db = new_graph()
        self.addCleanup(self.db.close)

    def test_study_scope_and_alleles(self):
        result = evidence(self.db)
        self.assertEqual(len(result["matches"]),2)
        self.assertEqual({m["sample_histology"] for m in result["matches"]},{"CPP"})
        self.assertEqual(result["pathways"][0]["reactome"],"R-HSA-171319")
        endpoints = {r["endpoint"]: r for r in result["studies"]}
        self.assertEqual(endpoints["frequency"]["n"],28)
        self.assertEqual(endpoints["progression"]["n"],21)
        self.assertIsNone(endpoints["expression"]["n"])
        self.assertFalse(self.db.execute("PRAGMA foreign_key_check").fetchall())

    def test_unversioned_mapping_is_insufficient(self):
        self.db.execute("DELETE FROM allele_map WHERE mapping='versioned'")
        self.assertFalse(evidence(self.db)["matches"])

    def test_build_and_alternate_base_must_match(self):
        self.db.execute("UPDATE allele_map SET build='GRCh38'")
        self.assertFalse(evidence(self.db)["matches"])
        self.db.execute("UPDATE allele_map SET build='GRCh37', alt='C'")
        self.assertFalse(evidence(self.db)["matches"])

    def test_no_call_is_counted_twice_for_different_transcripts(self):
        self.assertEqual(self.db.execute("SELECT count(*) FROM allele_trace").fetchone()[0], 2)
        self.assertFalse(evidence(self.db,alteration='c.-124C>A')["matches"])
