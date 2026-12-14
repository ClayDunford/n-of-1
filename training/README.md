# Supervised fine-tuning with LoRA

The notebook scores saved responses and requires no training. This folder supplies the experiment’s encoding, optimizer, checkpoint and generation logic with a portable local launcher. I removed the cluster paths and scheduler wrappers. The new launcher has not been used for a second full GPU training run.

The saved experiment trained [Qwen3.5 4B](https://huggingface.co/Qwen/Qwen3.5-4B) on a BYU H200. The source revision is in `student-revision.txt`. The run used PyTorch 2.9.1 with CUDA 12.8, PEFT 0.19.0 and Transformers 5.5.4. Weights and GPU dependencies are optional and excluded from the submission.

## Follow one report through the code

1. [prepare.py](../generation/prepare.py) rebuilds the 2,000 paired examples. The supervised target comes from the fictional answer key. A separate imaging experiment explored a larger teacher model.
2. [targets.py](targets.py) serializes the answer and masks prompt labels. I factored these operations out of the original encoder so the notebook can run the same logic without Torch.
3. [experiment.py](experiment.py) applies the Qwen chat template, disables thinking, checks the 1,024-token budget and creates the tensors. The adapter targets language-model attention query and value projections. Rank 8 and alpha 16 scale the learned update by 2. The base model stays frozen.
4. Each epoch shuffles the full index list with seed 42 or 43. Each report produces one gradient update. AdamW uses a learning rate of 0.0002, zero weight decay and gradient clipping at norm 1. The 4,000 loss values in [fit.json](../data/synthetic/fit.json) follow that order. The final reload check compares next-token logits before and after restoring the adapter.
5. [run.py](run.py) and [inference.py](inference.py) generate responses to the same 200 held-out prompts before and after training. The batch flag controls inference only. The [scorer](../pipeline/benchmark.py) compares responses with the keys.

## Optional GPU rerun

For a new run, use a separate Linux environment with a BF16-capable NVIDIA GPU, the dependencies below and a pre-downloaded copy of the specified model revision. Run from the project root.

```sh
python -m pip install -r training/requirements.txt
python training/run.py /path/to/local/Qwen3.5-4B --batch 8
python -m scripts.analysis --predictions training/results
```

The launcher uses local model files only. It reads evaluation prompts from `inputs.json` without labels, generates a baseline, fits only on `train.json`, and then generates the tuned predictions. Only the scoring command reads the held-out answers. It writes to `training/results/` and leaves the bundled predictions untouched. Use a new output directory for a different model or batch size.

Checkpoints are saved every ten optimizer updates. Repeating the same command resumes from the last checkpoint. A preflight run can use `--stop-after 10` and then resume without that argument. Use only checkpoints created by your own run. Runtime versions, GPU and batching can change responses. The supplied results remain the reference for the notebook.
