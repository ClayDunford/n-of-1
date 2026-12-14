"""Optional GPU rerun with a local Qwen3.5 4B checkpoint. See README.md."""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'data/synthetic'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkpoint', type=Path)
    parser.add_argument('--output', type=Path, default=HERE/'results')
    parser.add_argument('--batch', type=int, default=8)
    parser.add_argument('--stop-after', type=int, default=-1)
    args = parser.parse_args()
    if args.batch < 1 or not args.checkpoint.is_dir():
        parser.error('Provide a local checkpoint directory and a positive batch size.')
    args.tiny = False
    import torch, transformers, peft
    from transformers import AutoTokenizer, Qwen3_5ForConditionalGeneration
    from inference import predict
    import experiment as exp
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError('This optional rerun requires a BF16-capable CUDA GPU.')
    torch.set_num_threads(2)
    torch.manual_seed(42)
    revision = (HERE/'student-revision.txt').read_text().strip()
    key = hashlib.sha256(repr((revision, str(args.checkpoint.resolve()), torch.__version__,
                               transformers.__version__, peft.__version__, args.batch)).encode())
    for file in [HERE/'targets.py', HERE/'experiment.py', HERE/'inference.py', DATA/'train.json', DATA/'inputs.json']:
        key.update(file.read_bytes())
    fingerprint = key.hexdigest()
    lock = exp.lock(args.output)
    exp.once(args.output, fingerprint)
    tok = AutoTokenizer.from_pretrained(args.checkpoint, local_files_only=True)
    tok.padding_side = 'left'
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    model = Qwen3_5ForConditionalGeneration.from_pretrained(
        args.checkpoint, local_files_only=True, dtype=torch.bfloat16, device_map={'': 0})
    prompts = json.loads((DATA/'inputs.json').read_text())
    assert all(set(r)=={'id','task','system','report'} for r in prompts)
    predict(model,tok,prompts,args.output/'base','base',args,fingerprint)
    updated = exp.resume_train(model,tok,exp.read(DATA/'train.json'),args.output/'training',args,fingerprint)
    predict(updated,tok,prompts,args.output/'joint2000','joint2000',args,fingerprint)
    lock.close()


if __name__ == '__main__':
    main()
