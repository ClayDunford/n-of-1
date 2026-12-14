-- Standalone SQLite companion. Model claims, cohort calls and reference annotations
-- have different predicates. Loading the public graph never requires a patient DB.
PRAGMA foreign_keys = ON;
CREATE TABLE source (
    name TEXT PRIMARY KEY, sha256 TEXT NOT NULL, location TEXT NOT NULL
);
CREATE TABLE report (
    report_id TEXT PRIMARY KEY, text_sha256 TEXT NOT NULL, body TEXT NOT NULL,
    prompt_sha256 TEXT NOT NULL, source TEXT NOT NULL REFERENCES source
);
CREATE TABLE response (
    response_id TEXT PRIMARY KEY, report_id TEXT NOT NULL REFERENCES report,
    model TEXT NOT NULL, run_key TEXT NOT NULL, source TEXT NOT NULL REFERENCES source,
    raw TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('invalid','truncated','empty','parsed')),
    UNIQUE(report_id,run_key)
);
CREATE TABLE claim (
    claim_id TEXT PRIMARY KEY, response_id TEXT NOT NULL REFERENCES response,
    ordinal INTEGER NOT NULL, gene TEXT NOT NULL, alteration TEXT NOT NULL,
    result TEXT NOT NULL CHECK(result IN ('detected','not detected','indeterminate')),
    vaf TEXT NOT NULL, quote TEXT NOT NULL, start_char INTEGER, end_char INTEGER,
    literal_ok INTEGER NOT NULL CHECK(literal_ok IN (0,1)), checks TEXT NOT NULL,
    UNIQUE(response_id,ordinal),
    CHECK((start_char IS NULL AND end_char IS NULL AND literal_ok=0)
       OR (start_char IS NOT NULL AND end_char IS NOT NULL AND start_char>=0 AND end_char>start_char))
);
CREATE TABLE decision (
    revision INTEGER PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES claim,
    verdict TEXT NOT NULL CHECK(verdict IN ('accept','reject','pending')),
    reviewer TEXT NOT NULL CHECK(length(trim(reviewer))>0), note TEXT NOT NULL CHECK(length(trim(note))>0),
    decided_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE VIEW claim_review AS
SELECT c.*,r.model,r.report_id,d.verdict,d.note
FROM claim c JOIN response r USING(response_id)
LEFT JOIN decision d ON d.revision=(SELECT max(revision) FROM decision WHERE claim_id=c.claim_id);

-- No finding-level conclusion follows from an empty, rejected or missing response.
CREATE VIEW reviewed_detection AS
SELECT * FROM claim_review WHERE literal_ok=1 AND verdict='accept' AND result='detected';

CREATE TABLE sample (
    study TEXT, sample TEXT, patient_key TEXT NOT NULL, histology TEXT NOT NULL,
    age_at_dx TEXT, sample_type TEXT, source TEXT NOT NULL REFERENCES source,
    PRIMARY KEY(study,sample)
);
CREATE TABLE mutation (
    call_id TEXT PRIMARY KEY, study TEXT NOT NULL, sample TEXT NOT NULL,
    gene TEXT NOT NULL, build TEXT NOT NULL, chromosome TEXT NOT NULL,
    pos INTEGER NOT NULL, end_pos INTEGER NOT NULL, ref TEXT NOT NULL, alt TEXT NOT NULL,
    annotation TEXT, source TEXT NOT NULL REFERENCES source,
    FOREIGN KEY(study,sample) REFERENCES sample(study,sample)
);
CREATE TABLE pathway_link (
    gene TEXT NOT NULL, uniprot TEXT NOT NULL, reactome TEXT NOT NULL, pathway TEXT NOT NULL,
    checked TEXT NOT NULL, PRIMARY KEY(gene,uniprot,reactome)
);
CREATE VIEW public_variant_counts AS
SELECT histology,gene,build,chromosome,pos,end_pos,ref,alt,
       count(*) AS calls,count(DISTINCT study||':'||sample) AS samples,
       count(DISTINCT patient_key) AS patient_keys
FROM mutation JOIN sample USING(study,sample)
GROUP BY histology,gene,build,chromosome,pos,end_pos,ref,alt;

CREATE VIEW edges(src,rel,dst) AS
SELECT 'report:'||report_id,'HAS_RESPONSE','response:'||response_id FROM response
UNION ALL SELECT 'response:'||response_id,'PROPOSES','claim:'||claim_id FROM claim
UNION ALL SELECT 'claim:'||claim_id,'QUOTES','report:'||report_id FROM claim_review WHERE start_char IS NOT NULL
UNION ALL SELECT 'claim:'||claim_id,'MENTIONS','gene:'||gene FROM claim WHERE literal_ok=1
UNION ALL SELECT 'claim:'||claim_id,'REVIEWED_DETECTION_OF','gene:'||gene FROM reviewed_detection
UNION ALL SELECT 'public:'||patient_key,'HAS_SAMPLE','sample:'||study||':'||sample FROM sample
UNION ALL SELECT 'sample:'||study||':'||sample,'HAS_CALL','call:'||call_id FROM mutation
UNION ALL SELECT 'call:'||call_id,'IN_GENE','gene:'||gene FROM mutation
UNION ALL SELECT DISTINCT 'gene:'||gene,'ENCODES','uniprot:'||uniprot FROM pathway_link
UNION ALL SELECT DISTINCT 'uniprot:'||uniprot,'PARTICIPATES_IN','reactome:'||reactome FROM pathway_link;
