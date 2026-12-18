import re
from functools import lru_cache
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

def sentences(pages):
    result=[]
    for p in pages:
        text=re.sub(r'\s+', ' ', p['text']).strip()
        for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])', text):
            if len(s.split()) >= 8: result.append({'text':s,'page':p['page']})
    return result[:600]

def extract(pages, count=6):
    rows=sentences(pages)
    if not rows: return [{'text':p['text'][:500], 'page':p['page']} for p in pages if p['text'].strip()][:count]
    try:
        x=TfidfVectorizer(stop_words='english').fit_transform([r['text'] for r in rows])
        sim=(x @ x.T).toarray(); np.fill_diagonal(sim,0)
        sums=sim.sum(axis=1,keepdims=True)
        transition=np.divide(sim,sums,out=np.full_like(sim,1/len(rows)),where=sums!=0)
        rank=np.full(len(rows),1/len(rows))
        for _ in range(50): rank=.15/len(rows)+.85*transition.T@rank
        ids=sorted(np.argsort(-rank)[:count])
        return [rows[i] for i in ids]
    except ValueError: return rows[:count]

@lru_cache(maxsize=1)
def model():
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    name='sshleifer/distilbart-cnn-6-6'
    return AutoTokenizer.from_pretrained(name), AutoModelForSeq2SeqLM.from_pretrained(name).eval()

def summarize(pages, mode):
    evidence=extract(pages)
    if mode=='extractive': return {'summary':' '.join(r['text'] for r in evidence),'evidence':evidence,'model':'TextRank (TF-IDF)','warning':'Extracted sentences may omit important findings.'}
    import torch
    tokenizer, net=model()
    ids=tokenizer(' '.join(r['text'] for r in evidence),add_special_tokens=False)['input_ids']
    outputs=[]
    with torch.inference_mode():
        for i in range(0,len(ids),800):
            inputs=tokenizer(tokenizer.decode(ids[i:i+800]),return_tensors='pt',truncation=True,max_length=1024)
            out=net.generate(**inputs,max_new_tokens=120,num_beams=2,no_repeat_ngram_size=3)
            outputs.append(tokenizer.decode(out[0],skip_special_tokens=True))
    return {'summary':' '.join(outputs),'evidence':evidence,'model':'DistilBART + TextRank','warning':'AI paraphrases are not independently fact-verified; review source excerpts.'}
