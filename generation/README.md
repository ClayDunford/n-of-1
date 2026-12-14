# How the fictional data were made

Claude wrote both a report and a structured answer. Qwen received a separate extraction instruction and the report. The answer supplied the supervised target. The generalist trained on report text. The public pathology PDFs and longitudinal case files were separate experiments.

## Inspect a request

The [original brief](original.md) defined four schemas and the planned expansion. The [continuation brief](continuation.md) covered later training batches. A [fresh evaluation brief](evaluation.md) requested 50 unseen reports per task. During later automation, separate Claude CLI calls received a fixed system message, a brief and one ten-report assignment. The runner rotated writing styles and requested difficult examples. It checked returned JSONL locally and could retry a failed batch once.

From the repository root these commands print sample requests and replay saved data. They make no API calls.

~~~sh
python generation/prompt.py training molecular 022
python generation/prompt.py evaluation imaging 001
python generation/prepare.py
~~~

The prompt builder reproduces the later batch format. Earlier sessions used the broader briefs. Fresh generation is stochastic. The saved records make the rest of the experiment reproducible.

## Build the dataset

| Input | Role |
|---|---|
| [starter.json](starter.json) | 192 prepared examples, 48 per task. The first 144 molecular, pathology and therapy rows went through label review. The other 48 came from the earlier MRI training collection. |
| [batches.jsonl](batches.jsonl) | 204 original ten-row expansion batches consolidated in task and batch order. Each line contains an ID, task, report and answer. |
| [instructions.json](instructions.json) | The four extraction prompts attached during preparation. |
| [prepare.py](prepare.py) | Replays row checks, restores field order, assigns prompts and reconstructs the selected training file in memory. |

For each task, batch 001 supplies ten development examples. Batches 002–046 supply 450 training examples. Rows 01–02 of 047 bring that to 452. Adding the 48 starter examples gives 500 per task. The remaining 48 per task enter only the larger 2,192-report comparison. A separate set of 200 [test prompts](../data/synthetic/inputs.json) has its [answer keys](../data/synthetic/test.json) stored separately.

The checks reject malformed labels, unsupported copied spans and repeated examples. For near-duplicates we replace numbers with a placeholder and compare sets of five consecutive words. A Jaccard similarity of 0.35 or higher flags overlap. The starter set is indexed first for comparison with later examples. The check skips near-duplicate comparisons within that initial group.

## What needed judgment?

For example, a combined regimen shares one finding when its date and status agree. Distinct treatment events need separate findings. A negative molecular result must be stated explicitly. A protein stain alone does not qualify. The early pathology review separated differentiation and diagnostic qualifiers from grade. The imaging rules preserve resolved lesions even when no current size is given.

These conventions affect what counts as correct. Copy checks cannot catch every omission, wrong association or incorrect interpretation. Claude generated both training and evaluation material, and the full collection did not receive independent expert annotation.
