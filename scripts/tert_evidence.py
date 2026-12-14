"""Reproduce the public TERT comparison with python -m scripts.tert_evidence."""
import sqlite3
from contextlib import closing

from pipeline.molecular_analysis import variant_counts
from scripts import molecular_graph


def promoter_calls(db):
    """Keep each call's histology separate from other labels on the patient."""
    rows = db.execute("""
        SELECT m.call_id, m.alt, s.histology, s.patient_key, s.age_at_dx, s.study,
               EXISTS (
                   SELECT 1 FROM sample AS other
                   WHERE other.patient_key = s.patient_key AND other.histology = 'ACPP'
               ) AS any_acpp
        FROM mutation AS m
        JOIN sample AS s USING (study, sample)
        WHERE m.gene = 'TERT' AND m.build = 'GRCh37' AND m.chromosome = '5'
          AND m.pos = 1295228 AND m.end_pos = m.pos AND m.ref = 'G'
        ORDER BY m.alt, s.patient_key, s.study, m.call_id
    """)
    fields = [col[0] for col in rows.description]
    return [dict(zip(fields, row)) for row in rows]


def compare(db):
    calls = promoter_calls(db)
    hits = [r for r in calls if r["alt"] == "A"]
    return {
        "Position matches (calls)": len(calls),
        "Position matches (study-scoped IDs)": len({(r["study"], r["patient_key"]) for r in calls}),
        "Position matches (linked IDs)": len({r["patient_key"] for r in calls}),
        "G>A (histology, samples, linked IDs)": variant_counts(db, "TERT", "GRCh37", "5", 1295228, "G", "A"),
        "G>T (histology, samples, linked IDs)": variant_counts(db, "TERT", "GRCh37", "5", 1295228, "G", "T"),
        "G>A IDs with ACPP on the variant-bearing sample":
            len({r["patient_key"] for r in hits if r["histology"] == "ACPP"}),
        "G>A IDs with ACPP anywhere in their records":
            len({r["patient_key"] for r in hits if r["any_acpp"]}),
    }


if __name__ == "__main__":
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(molecular_graph.SCHEMA.read_text())
        molecular_graph.public_graph(db)
        for label, result in compare(db).items():
            print(label, result)
