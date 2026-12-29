"""Diagnostic only. Stop at the first generated plan. Never step from a proposed action."""
import argparse
from copy import copy
from pathlib import Path
import hashlib
import os
import random
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=OUT.parent/'run_20261226_10b_interaction'
NEW=OUT.parent/'run_20261226_13_heading'
COMMIT=OUT.parent/'run_20261226_25_yaw_choice'
SELECTION='f3c489bd08d9987656ac0c9f5d51985d30579ecf019e9202dea0de937fc13a34'
sys.path[:0]=[str(ROOT),str(HERE.parent)]
from scripts.evo_workers import enter,freeze,claim,resident,digest,save,utc
from scripts.evo_replay import read,ACTIONS
from core.evo_handoff.stream import _FirstBundle,sample_before

PREVIOUS=OUT.parent/'run_20261226_32_prompt'
HEADER=[151644,77091,198]
CODES=('STOP','↑','←','→')
PROMPT=' These are your historical observations'
INPUTS=('empty','repeat','real')
MODES=[(kind,label) for kind in INPUTS for label in range(2)]


class Record:
    def __init__(self,model,codes):
        self._wrapped=model
        self.codes=codes
        self.measurement=None

    def __getattr__(self,name):
        return getattr(self._wrapped,name)

    def generate(self,**kw):
        assert self.measurement is None and not kw['do_sample'] and kw['num_beams']==1
        ids=kw['inputs'][0].tolist()
        ans=self._wrapped.generate(**kw,output_logits=True,output_scores=True)
        j=len(HEADER)
        assert ans.sequences[0,:j].tolist()==HEADER and len(ans.logits)==len(ans.scores)==ans.sequences.shape[-1]
        logits=ans.logits[j][0].float()
        score=ans.scores[j][0].float()
        code=int(ans.sequences[0][j])
        assert code==int(score.argmax()) and code in self.codes
        self.measurement=dict(header=HEADER,position=j,raw=logits[self.codes].tolist(),scores=score[self.codes].tolist(),
               mass=float(logits.softmax(0)[self.codes].sum()),first=code,
               args=hashlib.sha256(repr(ids).encode()).hexdigest(),
               unexpanded_token_count=len(ids),memory_index=ids.count(-300),n_images=kw['images'].shape[1])
        return ans


def probe(world,expert,frame,slots,frames,kind,label,ids):
    from utils.utils import DEFAULT_MEMORY_TOKEN
    import torch
    start=time.perf_counter()
    n=expert.open(world.instruction,[],None)
    try:
        n.policy=copy(n.policy)
        capture=Record(n.policy.model,ids)
        use=kind!='empty'
        pre=n.policy.image_processor.preprocess
        views=frames if kind=='real' else [world.image()]*8
        if use:
            images=[pre(images=x,return_tensors='pt')['pixel_values'][0] for x in views]
            n.policy.model=_FirstBundle(capture,images,frame)
        else:n.policy.model=capture
        template=n.policy.preprocess_qwen
        audit={}
        def augment(sources,*args,**kwargs):
            assert kwargs['add_system'] and DEFAULT_MEMORY_TOKEN not in sources[0][0]['value']
            audit['source_sha']=hashlib.sha256(sources[0][0]['value'].encode()).hexdigest()
            audit['rng_before_template']=hashlib.sha256(repr(random.getstate()).encode()).hexdigest()
            extra=(PROMPT if label else '')+(' '+DEFAULT_MEMORY_TOKEN if use else '')
            if extra:sources[0][0]['value']+=extra+'.'
            result=template(sources,*args,**kwargs)
            text=sources[0][0]['value']
            audit['conjunction']=next(x for x in n.policy.conjunctions if text.endswith(' '+x+'<image>.'))
            return result
        n.policy.preprocess_qwen=augment
        with expert.isolate(), torch.no_grad():
            plan=n.propose(world.obs,frame)
        assert plan['generated'] and n.frames==[frame]
        record=capture.measurement
        assert record['memory_index']==int(use) and record['n_images']==1+8*use
        return dict(record,**audit,kind=kind,cue=label,initial=plan['actions'],slots=slots if use else [],
                    raw_text=plan['raw'],seconds=time.perf_counter()-start)
    finally:
        n.close()


def sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def measure(world,expert,r,st,codes):
    from habitat_sim.utils.common import quat_to_coeffs
    old=r['src']!='new'
    folder=(OLD if old else NEW)/'episodes'/('episode-'+r['eid'])
    def ref(arm):return read(folder/f'{st}_{arm}.json')
    source=ref('original')
    if old:
        prefix=source['prelude']
        assert prefix[:r['t']]==r['actions'][:r['t']]
        limit=r['t']
    else:
        a=r['side']
        prefix=r['actions']+[a]*3+[a if st=='side' else 5-a]*3
        limit=r['h']
    slots=sample_before(limit)
    assert source['slots']==slots and len(prefix)<500
    world.reset()
    assert world.instruction==r['original']
    seen={}
    for i,a in enumerate(prefix):
        if i in slots:seen[i]=world.image()
        world.step(a)
        assert not world.done
    images=[seen[i] for i in slots]
    assert list(map(sha,images))==source['prefix_hashes' if old else 'hashes']
    pose=world.env.sim.get_agent_state()
    point=dict(xyz=pose.position.tolist(),xyzw=quat_to_coeffs(pose.rotation).tolist(),
               rgb=sha(world.image()),depth=sha(world.obs['depth']),
               rng=hashlib.sha256(repr(random.getstate()).encode()).hexdigest())
    assert all(source['point'][k]==v for k,v in point.items())
    data={}
    former=read(PREVIOUS/'episodes'/('episode-'+r['eid'])/'scored.json')['observations'][st]
    assert point==former['point']
    for kind,label in MODES:
        s=probe(world,expert,len(prefix),slots,images,kind,label,codes)
        assert codes[ACTIONS.index(s['initial'][0])]==s['first']
        original=former['records'][kind+str(label)]
        assert all(original[k]==s[k] for k in ('args','source_sha','rng_before_template','conjunction','initial','slots','raw_text'))
        data[kind+str(label)]=s
        if (kind,label) in [('empty',0),('real',1),('repeat',1)]:
            arm={'empty':'original','real':'prefix' if old else 'history','repeat':'repeat'}[kind]
            assert s['initial']==ref(arm)['initial'],(r['eid'],st,arm,s['initial'],ref(arm)['initial'])
    for key in ('source_sha','rng_before_template','conjunction'):
        assert len({s[key] for s in data.values()})==1,(key,r['eid'],st)
    for label in '01':
        assert data['real'+label]['args']==data['repeat'+label]['args']
    return dict(point=point,records=data)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--gpu',type=int,required=True)
    parser.add_argument('--worker',action='store_true')
    parser.set_defaults(expert='streamvln')
    args=parser.parse_args()
    enter(HERE/'probe.py',args)
    assert digest(NEW/'heading.json')==SELECTION
    data=read(NEW/'heading.json')
    assert len(data)==len({r['eid'] for r in data})==82 and sum(r['src']=='new' for r in data)==41
    assert (COMMIT/'committed.json').is_file() and all(
            (NEW/f"episodes/episode-{r['eid']}/scored.json").is_file() for r in data)
    files=[HERE/'probe.py',HERE/'start.sh',ROOT/'core/evo_handoff/stream.py',
           ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py',ROOT/'scripts/evo_replay.py']
    files+=[HERE/'report_prompt.py',HERE.parent/PREVIOUS.name/'probe.py']
    freeze(OUT,files,dict(header=HEADER,previous=digest(PREVIOUS/'launch.json'),seed=100,budget=500,expert=args.expert,selection=SELECTION,
                         modes=[list(m) for m in MODES],commit=digest(COMMIT/'committed.json')))
    with resident(args,[r['eid'] for r in data],OUT,benchmark='r2r') as (world,expert,update):
        tokenizer=expert.policy.tokenizer
        assert tokenizer.encode("<|im_start|>assistant\n",add_special_tokens=False)==HEADER
        ids=[tokenizer.encode(x,add_special_tokens=False) for x in CODES]
        assert all(len(v)==1 for v in ids)
        codes=[v[0] for v in ids]
        for r in data:
            eid=r['eid']
            dest=OUT/f'episodes/episode-{eid}'
            with claim(dest) as ok:
                if not ok:continue
                conditions=('aligned','side') if r['src']=='new' else ('off','heading')
                res={}
                for st in conditions:
                    update('running',episode=eid,arm=st)
                    res[st]=measure(world(eid),expert,r,st,codes)
                save(dest/'scored.json',dict(eid=eid,scene=r['scene'],seed=100,src=r['src'],codes=codes,
                                             gpu=args.gpu,pid=os.getpid(),utc=utc(),observations=res))
                print('PROBED',eid,flush=True)


if __name__=='__main__':main()
