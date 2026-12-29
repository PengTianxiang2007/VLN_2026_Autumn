"""FG-R2R endpoint alignment. Retain literal spans of each original instruction."""
import ast
from collections import Counter
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re

from prepare import HERE, ROOT, OUT, BASE, ACT
from fetch_alignment import valid, FILE

# All lemmata different from a regular [-s, -ed, -ing] form in the fixed cohort.
SPECIAL={'s':'be','are':'be','is':'be','t':'not','sitting':'sit','closed':'close',
         'sliding':'slide','placed':'place'}


def map_spans(ep, g):
    path=ep['reference_path']
    assert g['path_id']==ep['trajectory_id'] and g['scan']==Path(ep['scene_id']).stem
    assert len(g['path'])==len(path)
    text=ep['instruction']['instruction_text']
    assert g['instructions'].count(text)==1
    i=g['instructions'].index(text)
    chunks=ast.literal_eval(g['new_instructions'])[i]
    segments=g['chunk_view'][i]
    assert len(segments)==len(chunks)
    # FG-R2R tokens are lemmata. Use them only to identify exact offsets.
    words=list(re.finditer(r'\w+',text))
    lemmas=sum(chunks,[])
    assert len(words)==len(lemmas)
    for match,lemma in zip(words,lemmas):
        w=match.group().lower()
        assert w in {lemma+end for end in ('','s','ed','ing')} or SPECIAL.get(w)==lemma, (w,lemma)
    arc=[0.]
    for a,b in zip(path,path[1:]):
        arc.append(arc[-1]+math.dist(a,b))
    spans=[]
    start=0
    for chunk,(l,r) in zip(chunks,segments):
        assert 1<=l<=r<=len(path)
        assert not spans or spans[-1]['end']<=r
        spans.append(dict(lo=words[start].start() if start else 0,begin=l,end=r,s=arc[r-1]))
        start+=len(chunk)
    return spans


def cut(spans,arc,eps=.25):
    # A singleton (turn/stop) has identical endpoints. The last chunk is protected.
    return sum(seg['s']<=arc+eps for seg in spans[:-1])


def frozen(path,data):
    if path.exists(): assert path.read_text()==data, path
    else:
        with path.open('x') as f: f.write(data)


def main():
    assets=Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets'
    raw=(assets/'FG-R2R'/FILE).read_bytes()
    assert valid(raw)
    fg={x['path_id']:x for x in json.loads(raw)}
    tasks=json.loads(gzip.open(assets/'StreamVLN/opennav100/rand100.json.gz').read())['episodes']
    tasks={str(e['episode_id']):e for e in tasks}
    corpus=json.loads((OUT/'oracle.json').read_text())
    spans={e:map_spans(ep,fg[ep['trajectory_id']]) for e,ep in tasks.items()}
    assert len(corpus)==len(spans)==100 and set(tasks)=={x['eid'] for x in corpus}
    frozen(OUT/'spans.json',json.dumps(spans,indent=1)+'\n')
    data=[]
    for r in corpus:
        if r['status']!='ready':continue
        k=r['eid']; sub=spans[k]
        n=cut(sub,r['sh'])
        assert r['text']==tasks[k]['instruction']['instruction_text']
        r.update(original=r.pop('text'),chunks=len(sub),cut=n,conservative=cut(sub,r['sh'],0.))
        r['residual']=r['original'][sub[n]['lo']:]
        r['overshoot']=r['original'][sub[min(n+1,len(sub)-1)]['lo']:]
        assert r['original'].endswith(r['residual']) and r['residual'].endswith(r['overshoot'])
        assert r['overshoot'].strip() and bool(n)==(r['original']!=r['residual'])
        # Check R2 native queue at the exact time control was interrupted. No outcomes are used.
        plans=[]
        with (BASE/f'episode-{k}/events.jsonl').open() as f:
            for s in f:
                ev=json.loads(s)
                if ev['kind']!='proposal': continue
                assert ev['frame']==len(plans)
                plans.append(ev['plan']['actions'])
                if ev['frame']==r['t']: break
        assert len(plans)==r['t']+1 and [ACT.index(x[0]) for x in plans[:-1]]==r['actions'][:r['t']]
        r.update(discarded=plans[-1],earlier=[])
        data.append(r)
    dest=OUT/'matched.json'
    frozen(dest,json.dumps(data,ensure_ascii=False,indent=1)+'\n')
    import io
    buf=io.StringIO(newline='')
    keys='eid scene chunks cut conservative goal_dist original residual overshoot'.split()
    w=csv.DictWriter(buf,keys,extrasaction='ignore',lineterminator='\n')
    w.writeheader()
    w.writerows(data)
    frozen(HERE/'cuts.csv',buf.getvalue())
    print(len(data),hashlib.sha256(dest.read_bytes()).hexdigest())
    print(Counter((r['goal_dist']>=3,r['cut']>0) for r in data))
    print('extra removals',sum(r['overshoot']!=r['residual'] for r in data))
    print('endpoint-sensitive',sum(r['cut']!=r['conservative'] for r in data))

if __name__=='__main__':main()
