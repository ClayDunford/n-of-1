"""Import public samples and verify structured molecular evidence."""
import csv
import hashlib
import io
import json
from pathlib import Path

from pipeline import engine, molecular, molecular_verify

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data/public/cbioportal_2026-12-08"
SCHEMA = ROOT / "schema/molecular_graph.sql"
LINKS = ROOT / "config/molecular_pathways.tsv"


def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def load(db, name, path, expected=None):
    data = path.read_bytes()
    if expected is not None and digest(data) != expected:
        raise ValueError(f"Changed source {name}")
    db.execute("INSERT INTO source VALUES(?,?,?)",
               (name, digest(data), str(path.relative_to(ROOT))))
    return data.decode()


def public_graph(db):
    links = csv.DictReader(io.StringIO(load(db, "pathways", LINKS)), delimiter="\t")
    db.executemany("INSERT INTO pathway_link VALUES(:gene,:uniprot,:reactome,:pathway,:checked)", links)
    clinical = json.loads(load(db, "clinical", PUBLIC / "cp_clinical.json"))
    samples = json.loads(load(db, "samples", PUBLIC / "cp_samples.json"))
    calls = json.loads(load(db, "mutations", PUBLIC / "cp_mutations.json"))
    identities = {(s["studyId"], s["sampleId"]): s["patientId"] for s in samples}
    if len(identities) != len(samples) or len(samples) != len(clinical):
        raise ValueError("Duplicate or missing sample")
    for s in clinical:
        study, sample, patient = s["study"], s["sample"], s["patient"]
        if identities[study, sample] != patient:
            raise ValueError("Mismatched public patient ID")
        # The four MSK cohorts reuse P- identifiers. Keep unrelated studies separate.
        namespace = ("MSK" if study in {"msk_ch_2020", "msk_ch_2023", "msk_impact_50k_2026",
                                        "csf_msk_2024", "msk_ctdna_vte_2024"}
                     and patient.startswith("P-") else study)
        db.execute("INSERT INTO sample VALUES(?,?,?,?,?,?,'clinical')",
                   (study, sample, namespace + ":" + patient, s["ONCOTREE_CODE"],
                    s.get("P_AGE_AT_DX"), s.get("SAMPLE_TYPE")))
    for study, group in calls.items():
        for index, row in enumerate(group):
            sample = row["sampleId"]
            if row["studyId"] != study or identities[study, sample] != row["patientId"]:
                raise ValueError("Unlinked public mutation")
            db.execute("INSERT INTO mutation VALUES(?,?,?,?,?,?,?,?,?,?,?,'mutations')",
                       (f"{study}:{index}", study, sample, row["gene"]["hugoGeneSymbol"],
                        row["ncbiBuild"], row["chr"], row["startPosition"], row["endPosition"],
                        row["referenceAllele"], row["variantAllele"], row.get("proteinChange")))


def response(db, report, pred, key, source):
    """Admit a prediction for a single known input. Keep the raw output with its run."""
    rid, text = report["id"], report["report"]
    if pred["id"] != rid or report["task"] != "molecular":
        raise ValueError("Prediction is not paired with this molecular report")
    stored = db.execute("SELECT text_sha256,prompt_sha256 FROM report WHERE report_id=?", (rid,)).fetchone()
    if stored != (digest(text), digest(report["system"])):
        raise ValueError("Report or prompt changed")
    answer = engine.parse(pred["raw"], molecular.MolecularAnswer)
    if pred["finish"] != "stop":
        state = "truncated"
    elif answer is None:
        state = "invalid"
    else:
        state = "parsed" if answer.findings else "empty"
    response_id = digest(json.dumps([key, rid, digest(text), digest(pred["raw"])]))
    db.execute("INSERT INTO response VALUES(?,?,?,?,?,?,?)",
               (response_id, rid, pred["model"], key, source, pred["raw"], state))
    if state != "parsed":
        return
    for i, f in enumerate(answer.findings):
        checks = molecular_verify.verify_finding(f.model_dump(), text)
        start, end = checks["source_span"] or (None, None)
        if start is not None and text[start:end] != f.evidence_quote:
            raise ValueError("Quote offset mismatch")
        db.execute("INSERT INTO claim VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (f"{response_id}:{i}", response_id, i, f.gene, f.alteration, f.result,
                    f.vaf, f.evidence_quote, start, end, int(checks["literal_fields_supported"]),
                    json.dumps(checks, sort_keys=True)))
