import os, sys, json, time, random, re, torch, torchaudio, numpy as np
from chatterbox.tts_turbo import ChatterboxTurboTTS
REF, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
G={1:"[gasp] Are you awake too? ... Don't make a sound. They follow sound.",
   2:"Who are you?",
   3:"Don't look behind you.",
   4:"[sigh] I don't know why... but everything is so quiet today."}
M="Sweetie... where did you go? Come home."
SEEDS=[(11,0.7),(22,0.85)]
jobs=[]
for v in ['af_heart','af_sarah','bf_isabella','turbo_default']:
    for n,t in G.items(): jobs.append((v,f'girl_{v}_{n}',t))
for v in ['af_kore','bf_emma']: jobs.append((v,f'mom_{v}',M))
m=ChatterboxTurboTTS.from_pretrained('cpu'); default=m.conds; cache={}
from faster_whisper import WhisperModel
wm=WhisperModel('small.en',device='cpu',compute_type='int8')
res={}
for v,name,t in jobs:
    if v not in cache:
        if v=='turbo_default': cache[v]=default
        else: m.prepare_conditionals(f'{REF}/{v}.wav'); cache[v]=m.conds
    m.conds=cache[v]
    for s,temp in SEEDS:
        torch.manual_seed(s); random.seed(s); np.random.seed(s)
        t0=time.time(); w=m.generate(t,temperature=temp)
        out=f'{OUT}/{name}_s{s}.wav'; torchaudio.save(out,w,m.sr)
        segs,_=wm.transcribe(out,language='en',beam_size=5)
        txt=' '.join(x.text.strip() for x in segs)
        res[f'{name}_s{s}']={'text':t,'asr':txt,'dur':round(w.shape[1]/m.sr,2),'temp':temp,'gen_s':round(time.time()-t0,1)}
        print(name,s,res[f'{name}_s{s}'],flush=True)
json.dump(res,open(f'{OUT}/scores.json','w'),indent=1)
