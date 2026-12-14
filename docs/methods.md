# Methods and interpretation

## From a report to a claim

For the public pathology exercise I used Apple Vision OCR after image cleanup and extracted structured answers with Apple's on-device model. The notebook starts from an OCR excerpt and a saved response. It checks that the quoted words occur, that the proposed value is supported, and that grade evidence is consistent. In the 100-report field table, 275 of 358 fields passed and 270 of those agreed with GDC. Review still matters because filtered results omit some values that match the reference. Two reports had been viewed in development.

The text engine and schema fallback are in [engine.py](../pipeline/engine.py). The optional [OCR module](../pipeline/ocr.py) uses macOS, ocrmac, PyMuPDF, NumPy, Pillow and OpenCV. Neither OCR nor the Apple model is invoked by the notebook. The presentation's private OCR and local refusal evaluations are excluded.

## Choosing and fitting a model

The design goal was local inference on a personal laptop. I trained a Qwen3.5 4B adapter on an NVIDIA H200 at BYU using supervised low-rank adaptation. All 2,000 input records were fictional, with 500 each for molecular, imaging, pathology and therapy. Training used rank 8, alpha 16, no dropout, AdamW at 0.0002, zero weight decay, and two passes with seeds 42 and 43 for the order. Only the query and value projection adapters were trainable. The loss ignores prompt tokens. The notebook plots the percent reduction in mean training loss for consecutive blocks of 100 steps relative to the first block.

The same 40 development examples, ten per task, were scored across training sizes. The highest exact count was 37 at 2,000 reports versus 36 at 2,192. That difference is one report. Training size and the number of updates varied together. This design used a fixed development split and a separate 200-report evaluation. No cross-validation or repeated-seed inference is implied.

## Three questions with different denominators

1. **Can the model fill in a complete report?** The scorer joins saved responses by ID, rejects malformed or truncated output, and compares multisets of findings. The exact criterion requires all scored fields and the MRI overall assessment. Evidence quotations are evaluated separately. A correct empty array can count as an exact match. Claude generated training and evaluation text, which may favor familiar styles.
2. **Does it transfer to public pathology?** GDC histology agreement is an exploratory check. Qwen used the same prompts in both runs. Apple's earlier extraction had a different schema and prompt. A registry label and the sampled pathology report can differ. These reports had already been studied during pipeline development.
3. **Does it recover measurements?** The longitudinal model was the four-task adapter. A size is counted together with its role, current or prior. Whitespace and multiplication signs are normalized. Units and multiplicity must match. An invalid output gets no exact credit. Pooled F1 is twice the number of matching measurements divided by the sum of predicted and expected measurements. Repeated scans from two fictional people do not establish clinical generalization.

The MRI specialist was trained separately on 100 synthetic MRI examples. The two 52-example runs used the same inputs with different label sources. The teacher filter used reference answers. Scores are the frozen automatic results, with lesion detection pooled over parsed reports and whole-report agreement over all 30. Label matching can fail on synonymous anatomy. These MRI results cannot be directly ranked against the generalist's 50 held-out imaging reports.

## Evidence graph and sample identity

[SQLite views](../schema/evidence.sql) connect public samples, mutation calls, alleles, pathways and published results. Only versioned coordinate mappings can support an allele match. The query requires the same genome build, position and both bases. Multiple transcripts mapping to the same allele count only once per call. The graph joins public calls to specimens using study and sample together. It links matching MSK identifiers across the included MSK studies, an assumption tested against study-scoped counts.

The public expression comparison in the last figure is a curated result from a separate paper. It groups two promoter alleles and does not measure expression in the cBioPortal specimens. Pathway membership provides context only. The graph does not infer the genotype of another lesion or suggest treatment.
