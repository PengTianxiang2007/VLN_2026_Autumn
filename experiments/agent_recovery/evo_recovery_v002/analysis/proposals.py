"""Audit changed judge inputs after full unblinding. No neural network is loaded."""
from collections import Counter
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from statistics import median

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
RESOURCE=Path(os.environ['VLN_RESOURCE_ROOT'])
sys.path[:0]=[str(ROOT),str(BASE),str(RESOURCE/'software/opennav-judges')]
from paired import table,read,dump
from core.evo_recovery import ACTIONS
from moon import navida_io
from moon.harness.chunking import ACTION_NAMES
from moon.harness.judge import build_judge_prompt,judge_messages


def processor():
    from transformers import AutoImageProcessor,AutoProcessor,__version__
    from PIL import Image
    navida_io.configure('qwen3_vl')
    base=RESOURCE/'models/MOON/base_policy/navida_qwen3vl_stage2_v2'
    compat={'extra_special_tokens':{}} if __version__.startswith('4.') else {}
    p=AutoProcessor.from_pretrained(str(base),local_files_only=True,**compat)
    p.image_processor=AutoImageProcessor.from_pretrained(str(base),use_fast=False,local_files_only=True)
    p.tokenizer.padding_side='left'
    assert p.tokenizer.encode('stop',add_special_tokens=False)==[9495]
    # Pixels never leave the processor. Only the exact deployed dimensions affect image token count.
    frames=[Image.new('RGB',navida_io.img_size(),(i*29,0,0)) for i in range(9)]
    print(__version__,navida_io.img_size(),type(p).__name__)
    return p,frames


def prompt(p,frames,s,check,actions):
    ids=[ACTIONS.index(a) for a in actions]
    assert ids==check['proposal'] and 0 not in ids
    recent=[ACTION_NAMES['SFLR'.index(c)] for c in s['prefix_actions'][-12:]]
    proposal=[ACTION_NAMES[x] for x in ids]
    text=build_judge_prompt(len(frames),s['instruction'],recent,proposal)
    v=p.apply_chat_template(judge_messages(text,frames),tokenize=False,add_generation_prompt=True)
    assert ', '.join(proposal) in v
    return v


def inspect(p,images,s):
    a=s['checks'][-1]
    b=s['counter']
    assert s['reason']=='scored' and (a['frames'],a['t'])==(b['frames'],b['t'])
    frames=images[:len(a['frames'])]
    x=prompt(p,frames,s,a,s['pending'])
    y=prompt(p,frames,s,b,s['probe'])
    assert x!=y
    # Apply the same multimodal processor in separate singleton batches, including image slots.
    left,right=[p(text=[v],images=[frames],return_tensors='pt',padding=True) for v in (x,y)]
    for k in ('image_grid_thw','pixel_values'):
        assert left[k].equal(right[k])
    u,v=[a['input_ids'][0][a['attention_mask'][0].bool()].tolist() for a in (left,right)]
    assert u!=v
    ix=next((i for i,(a,b) in enumerate(zip(u,v)) if a!=b),min(len(u),len(v)))
    assert ix>0
    def signature(ids):return sha256(json.dumps(ids).encode()).hexdigest()
    return dict(eid=s['eid'],seed=100,feasible=int(s['b'] is not None),first=int(s['pending'][0]!=s['probe'][0]),
          before=len(u),after=len(v),first_diff=ix,remaining_at_diff=(min(len(u),len(v))-ix),
          a_sha=signature(u),b_sha=signature(v),equal_score=int(a['score']==b['score']),
          raw=a['score'],new=b['score'],delta=b['score']-a['score'],clear=int(not b['alarm']))


def summarize(rows):
    if not rows:return {'n':0}
    return dict(n=len(rows),changed=sum(r['a_sha']!=r['b_sha'] for r in rows),
        equal_score=sum(r['equal_score'] for r in rows),delta_min=min(r['delta'] for r in rows),
        delta_max=max(r['delta'] for r in rows),median_abs_delta=median(abs(r['delta']) for r in rows),
        first_change=sum(r['first'] for r in rows),first_change_equal_score=sum(r['first']*r['equal_score'] for r in rows),
        token_count_changed=sum(r['before']!=r['after'] for r in rows),cleared=sum(r['clear'] for r in rows))


def main(number):
    study,=BASE.glob('run_*_'+str(number)+'_*')
    assert (study/'summary.json').is_file()
    with (HERE/f'recheck{number}.csv').open() as f:data=list(csv.DictReader(f))
    p,images=processor()
    items=[]
    for row in data:
        if row['reason']!='scored':continue
        stage='round'+row['block'] if number==44 else row['block']+'/episodes'
        s=read(OUT/study.name/stage/('episode-'+row['eid'])/'scored.json')
        u=inspect(p,images,s)
        assert u['equal_score']==int(row['equal_score']) and u['eid']==row['eid']
        items.append(dict(u,block=row['block']))
    result=dict(all=summarize(items),feasible=summarize([r for r in items if r['feasible']]))
    print(result)
    table(HERE/f'proposals{number}.csv',items)
    dump(HERE/f'proposals{number}.json',result)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('study',type=int,choices=[44,45])
    main(parser.parse_args().study)
