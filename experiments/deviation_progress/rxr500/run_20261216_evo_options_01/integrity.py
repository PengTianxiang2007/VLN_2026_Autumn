"""Audit inserted tokens in the free-text fields of otherwise valid JSON responses.

Never change the original trial or its scores. Repeat only technically affected
records as a separate sensitivity analysis with unchanged rules and settings.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import sys
from cohorts import HERE, OUT, OLD_OUT, GUARD, ROOT, read, sha, now, once
from inputs import examples, base, sp
from final_replay import task, check

PARASITE = re.compile(r'[a-z](?:Yes|No)\b|(?:Yes|No)[A-Z]|[!?]{3}|[a-z]![a-z]|[a-z]Yes[a-z]')


def affected(folder):
    cases = {}
    for f in sorted(folder.glob('*.jsonl')):
        for line in f.open():
            if not line.endswith('\n'):
                continue
            q = json.loads(line)
            if 'error' not in q and PARASITE.search(q.get('raw','')):
                cases.setdefault(f.stem, []).append([q['end'], q['job']])
    return cases


def repeat_text():
    frozen = check()
    source = OLD_OUT/'base'
    bad = affected(source)
    audit = dict(rule=PARASITE.pattern, version=sha(GUARD/'locked.json'), windows=bad)
    if not (HERE/'text_audit.json').exists():
        once(HERE/'text_audit.json', audit)
    assert read(HERE/'text_audit.json')==audit
    dest = OUT/'check_text'
    dest.mkdir(exist_ok=True, parents=True)
    cases,image,_ = examples('final')
    ports = list(read(OUT/'ports.json').items())
    config = dict(frozen,features=['repeat'],settings=frozen['settings'][:1])
    def run(entry):
        idx,k = entry
        slot,url=ports[idx%len(ports)]
        if not (dest/(k+'.json')).is_file():
            task(cases[k],slot,url,image,dest,config)
        print(now(),'text pass',idx+1,flush=True)
    with ThreadPoolExecutor(len(ports)) as pool:
        list(pool.map(run, enumerate(bad)))
    assert not affected(dest)
    print(now(),'finished',len(bad))


def repeat_votes():
    from online import Frontier
    from probe import Judge
    from policies import flow
    from operating import risk
    from PIL import Image
    import numpy as np
    frozen=check()
    keys=read(HERE/'text_audit.json')['windows']
    assert not affected(OUT/'check_text')
    cases,image,_ = examples('final')
    ports = list(read(OUT/'ports.json').items())
    dest = OUT/'check_votes'
    dest.mkdir(exist_ok=True, parents=True)
    def run(entry):
        idx,k = entry
        p=dest/(k+'.json')
        if p.is_file():return
        c=cases[k]
        src=read(OUT/'check_text'/(k+'.json'))
        assert src['key']==k
        slot,url=ports[idx%len(ports)]
        judge=Judge(url,image,dest/(k+'.jsonl'))
        def ask(ids,end,*a):
            assert max(ids)==end<=limit
            return judge.ask(c,ids,end,*a)
        def thumb(j):
            assert j<=limit
            with Image.open(ROOT/c['capture']/f'{j:04d}.png') as im:
                return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
        front=Frontier(ask,thumb,set(frozen['features']))
        active={m['name']:[] for m in frozen['settings']}
        for w in src['windows']:
            limit=w['end']
            x=front.advance(w,c['actions'][w['start']:limit])
            for m in frozen['settings']:
                score=x['base'] if m['version']==58 else risk(x,m['version'])
                if score>=m['terminal' if w['stop'] else 'early']:
                    active[m['name']].append(dict(frame=limit,stop=w['stop']))
        assert front.extra['repeat']==src['extra']['repeat']
        base.write(p,dict(key=k,active=active,extra=front.extra))
    with ThreadPoolExecutor(len(ports)) as pool:
        list(pool.map(run,enumerate(keys)))
    print(now(),'votes finished',len(keys))


def sensitivity():
    from stability import totals, paired
    from meter import save_csv
    keys=read(HERE/'text_audit.json')['windows']
    decisions={k:read(OUT/'check_votes'/(k+'.json'))['active'] for k in keys}
    metrics=[]
    for m in read(GUARD/'locked.json')['settings']:
        name=m['name']
        old=[r for r in sp.rows(GUARD/'independent_cases.csv') if r['name']==name]
        assert len(old)==150
        new=[]
        for r in old:
            for col in ('success','alarm','early'):
                r[col]=int(r[col])
            r['spl']=float(r['spl'])
            s=dict(r)
            if r['key'] in keys:
                hits=decisions[r['key']][name]
                s.update(alarm=int(bool(hits)),early=int(bool(hits and not hits[0]['stop'])))
            new.append(s)
        res=totals(new)
        metrics.append(dict(name=name,**res,**paired(old,new)))
        print(name,res['hit'],res['fail'],res['alert'],res['success'],res['early_hit'],res['early_alert'])
    save_csv(HERE/'sensitivity_c.csv',metrics)


if __name__=='__main__':
    {'text':repeat_text,'votes':repeat_votes,'report':sensitivity}[sys.argv[1]]()
