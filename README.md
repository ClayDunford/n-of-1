# An N of 1 · Fine-tuning Qwen3.5 4B for oncology reports

Clay Dunford · Computational Cancer Biology

**[Open the executed notebook](model_training.ipynb)** · **[View interactive presentation](https://claydunford.com/n-of-1/0287cea93a9b690554bb37e9.html)** · [Generation prompts and data](generation/README.md) · [GPU training instructions](training/README.md) · [Data sources](docs/data.md)

My experience gathering my mom’s medical records raised a question for me. Could a patient use a small model on a personal laptop to turn scattered oncology reports into a structured dataset? For this project, I tested whether training on fictional reports could improve how accurately a model extracts findings from clinical text.

On 200 held-out fictional reports, fine-tuning increased whole-report exact agreement from **31.5% to 77.0%**. The notebook includes the results and figures, so you can read it without installing anything.

## How I built and tested the model

| Notebook sections | What to look for |
|---|---|
| 1–3 · Synthetic data | Follow a fictional EGFR report from the [generation prompt](generation/original.md) to its answer key. See how I separated training, validation and test reports and [checked for duplicates](generation/prepare.py). |
| 4 · Base model selection | Compare four models on structured output and measurement extraction. I chose Qwen3.5 4B for its consistent JSON responses, local inference and support for fine-tuning. |
| 5–7 · Supervised fine-tuning | See how [label masking](training/targets.py) restricts loss to the answer tokens and how [low-rank adaptation (LoRA)](training/experiment.py) updates 917,504 parameters while keeping the base weights frozen. |
| 8–10 · Training and evaluation | Plot the loss across 4,000 updates, then [score](pipeline/benchmark.py) the base and fine-tuned models on the same 200 reports. |

### How the data split worked

Claude generated fictional reports and structured answers for four tasks. I combined 192 starter reports with 2,040 additional reports and reserved 40 for validation. That left 2,192 training candidates. I compared the base model and six training sizes on the same validation set.

The selected adapter trained on **2,000 reports**, 500 per task, for two epochs on an NVIDIA H200 at BYU. It matched 37 of 40 validation reports, one more than the adapter trained on all 2,192 candidates. I used a separately generated set of 200 reports for the final comparison.

## What changed after fine-tuning?

![Exact matches out of 50 reports per task. Pathology improved most, from 3 to 45. Imaging remained the hardest task, with 26 exact matches after tuning.](figures/03_holdout.png)

A report counted as exact when the response followed the schema, matched every scored field and contained no missing or extra findings. Imaging also required the overall assessment to match. I checked supporting quotations separately.

Among the 140 reports containing at least one eligible finding, exact agreement rose from **26/140 to 97/140**. The improvement therefore extended to reports where the model had to extract clinical details.

Claude generated both the training and test examples, so shared writing styles and labeling conventions may inflate performance. In a separate comparison with public TCGA pathology data, both models matched 84 of 100 histology labels. That comparison measured a single field. Clinical generalization remains an open question.

The [supplementary notebook](analysis.ipynb) covers the TCGA comparison, longitudinal imaging and specimen-level TERT analysis. See [methods and limitations](docs/methods.md) for scoring details.

## Reproduce the notebook

Use Python 3.12 from the repository root. After installation, the notebook runs offline on a CPU using saved fictional reports, training logs and model responses. No Claude account, model download or GPU is required.

~~~sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python reproduce.py
~~~

On Windows, activate the environment with `.venv\Scripts\activate`. For interactive use, run `jupyter lab model_training.ipynb`. The reproduction script executes the notebook, checks for four figures and saves the refreshed outputs in place.

To reconstruct the selected training data in memory, compare it byte for byte with the saved file and run the tests, use the following commands.

~~~sh
python generation/prepare.py
python -m unittest discover -s tests
~~~

The notebook displays the GPU training code as examples. To train a new adapter, follow the [GPU setup and checkpoint instructions](training/README.md).

## Contributions and AI acknowledgment

I developed the research questions and experimental design, defined the clinical data requirements and gathered the records that motivated the project. I led model selection and evaluation design, implemented and debugged the core extraction and evaluation pipeline with feedback from Codex and Claude Code, and manually reviewed disagreements. I also wrote the notebook used to demonstrate the training code.

I used Claude Code (Claude Opus 5.5) to generate fictional reports and reference answers from predefined extraction schemas. TCGA and LUMIERE informed pipeline development and evaluation. Codex and Claude assisted with training infrastructure, HPC job submission, the SQLite knowledge graph, visualization, testing, documentation and packaging.

The submission excludes private medical records. The initial model comparison includes aggregate counts from selected clinical inputs. The reproducible analyses use fictional examples and public research data.
