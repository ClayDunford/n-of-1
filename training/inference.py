"""Generate predictions using reports and prompts only."""
import time
import torch
import experiment as exp

@torch.inference_mode()
def predict(model,tok,rows,dest,name,args,fingerprint):
    dest.mkdir(exist_ok=True,parents=True)
    exp.once(dest,fingerprint)
    out=dest/"predictions.json"
    preds=exp.read(out) if out.exists() else []
    assert [x["id"] for x in preds]==[x["id"] for x in rows[:len(preds)]]
    model.eval()
    eos=tok.convert_tokens_to_ids("<|im_end|>")
    while len(preds)<len(rows):
        part=rows[len(preds):len(preds)+args.batch]
        prompts=[tok.apply_chat_template([{"role":"system","content":r["system"]},{"role":"user","content":r["report"]}],
                 tokenize=False,add_generation_prompt=True,enable_thinking=False) for r in part]
        x=tok(prompts,padding=True,return_tensors="pt",add_special_tokens=False).to(model.device)
        t=time.monotonic()
        seq=model.generate(input_ids=x.input_ids,attention_mask=x.attention_mask,do_sample=False,use_cache=True,
            max_new_tokens=2 if args.tiny else 768,pad_token_id=tok.pad_token_id,eos_token_id=eos)
        generated=seq[:,x.input_ids.shape[1]:].tolist()
        elapsed=time.monotonic()-t
        for row,ids in zip(part,generated,strict=True):
            stop=eos in ids
            if stop: ids=ids[:ids.index(eos)]
            preds.append(dict(id=row["id"],model=name,raw=tok.decode(ids,skip_special_tokens=True),
                              tokens=len(ids),finish="stop" if stop else "length",batch_seconds=elapsed))
        exp.save(out,preds)
        print(name,len(preds),"/",len(rows),flush=True)
    exp.save(dest/"done.json",{"n":len(rows),"model":name,"key":fingerprint})
