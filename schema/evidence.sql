-- Add a specimen and literature layer to a new public graph.
CREATE TABLE publication (
    doi TEXT PRIMARY KEY, citation TEXT NOT NULL, url TEXT NOT NULL,
    gene TEXT NOT NULL, exposure TEXT NOT NULL, source TEXT NOT NULL REFERENCES source
);
CREATE TABLE study_result (
    doi TEXT REFERENCES publication, endpoint TEXT NOT NULL,
    population TEXT NOT NULL, unit TEXT NOT NULL, n INTEGER, positive INTEGER,
    value REAL, comparison REAL, description TEXT NOT NULL, test TEXT, p REAL, location TEXT NOT NULL,
    PRIMARY KEY (doi,endpoint), CHECK (positive BETWEEN 0 AND n), CHECK (p BETWEEN 0 AND 1)
);
CREATE TABLE allele_map (
    gene TEXT, alteration TEXT, transcript TEXT, build TEXT, chromosome TEXT NOT NULL,
    pos INTEGER NOT NULL, ref TEXT NOT NULL, alt TEXT NOT NULL,
    mapping TEXT NOT NULL CHECK(mapping IN ('versioned','provisional')), reference_url TEXT NOT NULL,
    PRIMARY KEY (gene, alteration, transcript, build)
);
CREATE VIEW allele_trace AS
SELECT DISTINCT a.gene, a.alteration, a.build, a.chromosome, a.pos, a.ref, a.alt,
       m.call_id, m.study, m.sample, s.histology AS sample_histology, s.patient_key
FROM allele_map a JOIN mutation m ON m.gene=a.gene AND m.build=a.build
   AND m.chromosome=a.chromosome AND m.pos=a.pos AND m.end_pos=a.pos
   AND m.ref=a.ref AND m.alt=a.alt
JOIN sample s ON m.study=s.study AND m.sample=s.sample
WHERE a.mapping='versioned';

CREATE VIEW evidence_edges(src,rel,dst) AS
SELECT src,rel,dst FROM edges
UNION ALL SELECT 'allele:'||gene||':'||alteration,'MATCHES_ALLELE','call:'||call_id FROM allele_trace
UNION ALL SELECT DISTINCT 'allele:'||gene||':'||alteration,'IN_GENE','gene:'||gene
    FROM allele_map WHERE mapping='versioned'
UNION ALL SELECT 'gene:'||gene,'STUDIED_IN','paper:'||doi FROM publication
UNION ALL SELECT 'paper:'||doi,'REPORTS','result:'||doi||'/'||endpoint FROM study_result;
