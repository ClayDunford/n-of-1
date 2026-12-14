# Data and provenance

All paths below are relative to the repository root. The analysis uses a saved snapshot so it can run offline.

## Training sources

Start with the [generation guide](../generation/README.md) for the Claude prompts, 192 prepared starter records and 2,040 expansion records. The selected 2,000 rows combine starter and expansion data. The 40 development rows and 192 additional candidates explain the difference between the generated pool and the selected training file.

## Public sources

- **TCGA glioma pathology.** [NCI Genomic Data Commons](https://portal.gdc.cancer.gov/), release 46.0, downloaded December 8, 2026. Filters were TCGA-GBM, TCGA-LGG, Clinical, Pathology Report, PDF and open access. The manifest listed 1,137 reports from 1,119 cases. Twenty reports were used for development and 100 for testing. `data/public/pathology.json` contains two OCR lines and the saved answer for TCGA-QH-A65Z. `apple.csv` and `qwen.csv` contain field outcomes with consistent replacement case keys. No scanned pages are distributed.
- **Choroid plexus tumors.** [cBioPortal](https://www.cbioportal.org/) API snapshot of December 8, 2026. The `cp_*.json` extracts contain 27 samples across seven studies with codes CPP, ACPP or CPC. Only the fields needed for linkage, histology, age and variant analysis were retained. Sample and patient identifiers were replaced consistently within this release. Source studies remain in the files, including [MSK-IMPACT](https://www.cbioportal.org/study/summary?id=msk_impact_50k_2026) and the [MSK CSF cohort](https://www.cbioportal.org/study/summary?id=csf_msk_2024). See [cBioPortal data guidance](https://www.cbioportal.org/datasets) and the original studies when reusing data.
- **Variant and pathway annotations.** `config/tert_coordinates.tsv` maps versioned TERT transcripts to GRCh37 using [ClinVar](https://www.ncbi.nlm.nih.gov/clinvar/RCV002223145/). `config/molecular_pathways.tsv` links [UniProt O14746](https://www.uniprot.org/uniprotkb/O14746/entry) to [Reactome R-HSA-171319](https://reactome.org/content/detail/R-HSA-171319).
- **Published results.** `config/tert_study.json` records selected observations and their locations in [Thomas et al., Neuro-Oncology (2021)](https://doi.org/10.1093/neuonc/noaa267). These observations remain separate from the mutation cohort.
- **Dataset assessment.** I also examined [LUMIERE](https://doi.org/10.1038/s41597-022-01881-7) for measurement labels. The ratings did not supply a complete lesion-level answer key. Neither LUMIERE nor TCGA supplied training records.

## Fictional data and evaluation exports

| File in `data/synthetic/` | Role |
|---|---|
| `train.json` | 2,000 fictional reports with prompts and answer keys for the selected model |
| `fit.json` | Per-step loss, parameter count, and reload check from the 4,000-update training run |
| `multitask.csv` | Per-report scores for seven development conditions and the two final arms |
| `inputs.json` | 200 fictional evaluation inputs without reference answers |
| `test.json` | Same inputs with the separate answer key used for scoring |
| `base.json`, `joint2000.json` | Saved text responses, IDs and finish flags for both versions of the model |
| `mri.csv` | Frozen counts and exact rates for seven MRI configurations, ten fictional patients with three visits each |
| `sizes.json` | Size fields and keyed observations for 229 unique fictional imaging reports. Null means the model output failed validation. Empty lists mean valid empty predictions. |
| `longitudinal.csv` | Original per-report size scores for checking the recomputed outputs |

SYN01 was for development. SYN02 and SYN03 provided 69 and 59 unique keyed imaging reports. Of 243 radiology inputs across three fictional histories, six duplicates and eight reports without lesion keys were excluded. The early scanned documents used OCR. The same imaging prompt was used on CT and MRI. Measurements follow the reported text, including any intentionally planted errors. The size benchmark does not establish lesion identity across scans.

The eight synthetic unit-test records in `eval/imaging/v1/development.jsonl` deliberately include incorrect predictions.
