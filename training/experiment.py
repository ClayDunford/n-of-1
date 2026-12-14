"""Training loop and checkpoint logic from the supervised 2,000-report run."""
import fcntl, hashlib, json, os, random
from pathlib import Path as P
import torch
if __package__:
    from .targets import answer_text, supervised_pair
else:
    from targets import answer_text, supervised_pair
from peft import get_peft_model, LoraConfig, PeftModel

def sha(data):return hashlib.sha256(data).hexdigest()
def read(path):return json.loads(P(path).read_text())
def write(path,data):
    path=P(path)
    tmp=path.with_suffix(path.suffix+'.partial')
    tmp.write_text(data)
    tmp.replace(path)
def save(p,obj):write(p,json.dumps(obj,ensure_ascii=False,indent=1))
def encode_rows(rows):return ''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows)
def lock(folder):
    folder.mkdir(exist_ok=True,parents=True)
    f=(folder/'lock').open('a')
    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    return f
def once(folder,key):
    p=folder/'fingerprint'
    if p.exists() and p.read_text()!=key:raise RuntimeError(f'{folder} mismatch in data, model or code. Use a fresh version directory.')
    write(p,key)
def deadline(*args):raise SystemExit(75)
def encode(tokenizer, row):
    prompt=tokenizer.apply_chat_template(
        [{"role":"system","content":row["system"]},{"role":"user","content":row["report"]}],
        tokenize=False, add_generation_prompt=True, enable_thinking=False)
    target=answer_text(row)
    context=tokenizer.encode(prompt,add_special_tokens=False)
    answer=tokenizer.encode(target,add_special_tokens=False)+[tokenizer.convert_tokens_to_ids("<|im_end|>")]
    if len(context)+len(answer)>1024 or tokenizer.decode(answer[:-1])!=target:
        raise ValueError("Target cannot be trained losslessly within the context budget")
    ids, labels = supervised_pair(context, answer)
    return torch.tensor([ids]), torch.tensor([labels]), len(context)

def resume_train(base,tok,rows,folder,args,key):
    folder.mkdir(exist_ok=True,parents=True)
    once(folder,sha((key+json.dumps(rows)).encode()))
    adapter=folder/'adapter'
    if adapter.exists():
        print(folder,'reloading finished adapter')
        return PeftModel.from_pretrained(base,adapter,is_trainable=False)
    torch.manual_seed(42)
    cfg=LoraConfig(r=8,lora_alpha=16,lora_dropout=0.,bias='none',task_type='CAUSAL_LM',
        target_modules=r'.*language_model\.layers\.\d+\.self_attn\.(q_proj|v_proj)')
    model=get_peft_model(base,cfg)
    params={n:p for n,p in model.named_parameters() if p.requires_grad}
    if not params or any('lora_' not in k or 'language_model' not in k for k in params):
        raise RuntimeError('unexpected trainable layer')
    opt=torch.optim.AdamW(params.values(),lr=2e-4,weight_decay=0)
    order=[]
    for epoch in range(2):
        ids=list(range(len(rows)))
        random.Random(42+epoch).shuffle(ids)
        order.extend(ids)
    examples=[encode(tok,row) for row in rows]
    if not examples:raise ValueError('No qualifying training rows')
    checkpoint=folder/'resume.pt'
    losses=[]
    if checkpoint.exists():
        state=torch.load(checkpoint,map_location='cpu',weights_only=True)
        if state['key']!=key or state['order']!=order or params.keys()!=state['weights'].keys():
            raise RuntimeError('Stale checkpoint')
        with torch.no_grad():
            for n,p in params.items():p.copy_(state['weights'][n])
        opt.load_state_dict(state['optimizer'])
        losses=state['losses']
        torch.set_rng_state(state['cpu_rng'])
        if not args.tiny:torch.cuda.set_rng_state(state['gpu_rng'])
        print(folder,'resuming after step',len(losses))
    model.train()
    for step in range(len(losses),len(order)):
        i=order[step]
        x,y,_=examples[i]
        opt.zero_grad(set_to_none=True)
        loss=model(input_ids=x.to(model.device),labels=y.to(model.device),use_cache=False).loss
        if not torch.isfinite(loss):raise RuntimeError('nonfinite loss')
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(list(params.values()),1.,error_if_nonfinite=True)
        if norm.item()==0:raise RuntimeError('zero gradient')
        opt.step()
        losses.append(loss.item())
        if len(losses)%10==0 or len(losses)==len(order) or len(losses)==args.stop_after:
            tmp=folder/'resume.partial'
            torch.save(dict(key=key,order=order,losses=losses,optimizer=opt.state_dict(),
                weights={n:p.detach().cpu() for n,p in params.items()},cpu_rng=torch.get_rng_state(),
                gpu_rng=None if args.tiny else torch.cuda.get_rng_state()),tmp)
            tmp.replace(checkpoint)
            print(folder,len(losses),'/',len(order),'loss',round(loss.item(),5),flush=True)
            if len(losses)==args.stop_after:raise SystemExit(75)
    model.eval()
    with torch.no_grad():
        probe=examples[0][0][:,:examples[0][2]].to(model.device)
        def logits(m):return m.eval()(input_ids=probe,use_cache=False,logits_to_keep=1).logits.detach().float().cpu()
        before=logits(model)
        tmp=folder/'adapter.partial'
        model.save_pretrained(tmp,save_embedding_layers=False)
        restored=PeftModel.from_pretrained(model.unload(),tmp,is_trainable=False)
        torch.testing.assert_close(before,logits(restored),rtol=1e-4,atol=1e-4)
        save(folder/'fit.json',dict(examples=len(rows),steps=len(losses),losses=losses,trainable=sum(p.numel() for p in params.values()),reload=True))
        tmp.rename(adapter)
    return restored
