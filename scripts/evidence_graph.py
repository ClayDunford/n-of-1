"""Join study findings and public calls without pooling cohorts."""
import csv
import io
import json
import sqlite3

from scripts import molecular_graph as graph


def new_graph():
    db = sqlite3.connect(":memory:")
    db.executescript(graph.SCHEMA.read_text())
    extension = graph.ROOT / "schema/evidence.sql"
    db.executescript(extension.read_text())
    with db:
        graph.load(db, "schema", graph.SCHEMA)
        graph.load(db, "evidence", extension)
        graph.public_graph(db)
        config = graph.ROOT / "config"
        text = graph.load(db, "coordinates", config / "tert_coordinates.tsv")
        db.executemany("INSERT INTO allele_map VALUES(?,?,?,?,?,?,?,?,?,?)",
                       list(csv.reader(io.StringIO(text), delimiter="\t"))[1:])
        study = json.loads(graph.load(db, "paper", config / "tert_study.json"))
        db.execute("INSERT INTO publication VALUES(:doi,:citation,:url,:gene,:exposure,'paper')", study)
        for result in study["results"]:
            db.execute("""INSERT INTO study_result VALUES(
                :doi,:endpoint,:population,:unit,:n,:positive,:value,:comparison,
                :description,:test,:p,:location)""",
                dict.fromkeys(["n","positive","value","comparison","test","p"]) |
                result | {"doi": study["doi"]})
    return db


def evidence(db, gene='TERT', alteration='c.-124C>T'):
    """Query public calls using curated, versioned allele coordinates."""
    start = f"allele:{gene}:{alteration}"
    def rows(query):
        cur = db.execute(query, (start,))
        fields = [c[0] for c in cur.description]
        return [dict(zip(fields, row)) for row in cur]
    matches = rows("""SELECT e.rel,t.call_id,t.sample_histology,t.patient_key
        FROM evidence_edges e JOIN allele_trace t
        ON e.dst='call:'||t.call_id AND e.src='allele:'||t.gene||':'||t.alteration
        WHERE e.src=? AND e.rel='MATCHES_ALLELE' ORDER BY t.call_id""")
    pathways = rows("""SELECT l.gene,l.uniprot,l.reactome,l.pathway FROM evidence_edges g
        JOIN evidence_edges p ON p.src=g.dst AND p.rel='ENCODES'
        JOIN evidence_edges a ON a.src=p.dst AND a.rel='PARTICIPATES_IN'
        JOIN pathway_link l ON g.dst='gene:'||l.gene AND p.dst='uniprot:'||l.uniprot
                          AND a.dst='reactome:'||l.reactome
        WHERE g.src=? AND g.rel='IN_GENE'""")
    studies = rows("""SELECT pub.citation,pub.url,pub.exposure,r.* FROM evidence_edges g
        JOIN evidence_edges p ON g.dst=p.src AND p.rel='STUDIED_IN'
        JOIN evidence_edges a ON p.dst=a.src AND a.rel='REPORTS'
        JOIN publication pub ON p.dst='paper:'||pub.doi
        JOIN study_result r ON r.doi=pub.doi AND a.dst='result:'||r.doi||'/'||r.endpoint
        WHERE g.src=? AND g.rel='IN_GENE' ORDER BY r.endpoint""")
    return {"matches": matches, "pathways": pathways, "studies": studies}
