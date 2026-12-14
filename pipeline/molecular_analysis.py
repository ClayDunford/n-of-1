import argparse
from pathlib import Path
import sqlite3


def variant_counts(db, gene, build, chrom, pos, ref, alt):
    sql = """SELECT histology, samples, patient_keys
                 FROM public_variant_counts
                 WHERE gene = ? AND build = ? AND chromosome = ?
                   AND pos = ? AND ref = ? AND alt = ?
                   AND end_pos = pos
                 ORDER BY histology"""
    params = (gene, build, chrom, pos, ref, alt)
    return db.execute(sql, params).fetchall()

def main():
    parser = argparse.ArgumentParser(description="Count public samples and patients for two TERT alleles.")
    parser.add_argument("database", type=Path)
    args = parser.parse_args()

    db = sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)
    for alt in ("A", "T"):
        counts = variant_counts(db, "TERT", "GRCh37", "5", 1295228, "G", alt)
        print(f"TERT G>{alt}", counts)
    db.close()


if __name__ == "__main__":
    main()