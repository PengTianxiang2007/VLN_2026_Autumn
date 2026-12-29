"""Causal replays of v106 with local stall only and with both pixel tests removed."""
import argparse
from collections import Counter
from sources import DEST, verify, fronts, source, expert, read, DATA
from adapter import Responses, Monitor, decide, requirements
from policies import repetition
from inquiry import Gate
import json


def one(c,group,key,policy,kind):
    src=source(group,key)
    by_end={r['t']:r for r in src['extra']['repeat']}
    replies=Responses(group,key)
    agent=Monitor(c['instruction'],requirements(policy),replies.ask,classify=replies.stage)
    rows=[]
    for w in src['windows']:
        t=replies.active=w['end']
        rep=by_end.get(t)
        if kind=='off':rep=None
        if rep and kind=='local':rep=dict(rep,revisit=255,anchor=None)
        x=agent.advance(w,c['actions'][w['start']:t],rep)
        d=decide(x,{'a':policy})['a']
        rows.append(dict(t=t,alarm=d['alarm'],wide=d['review'],score=d['score'],stalled=x['stalled'],
                         route=x['route_check']))
    return rows


def compare(group):
    out=DEST/'ablate'
    out.mkdir(exist_ok=True)
    changed={}
    configs=verify()['policies']['v106']
    for k,c in fronts(group):
        bars=source(group,k)['extra']['repeat']
        if not list(repetition(bars,2,3,2.55)):continue
        a=read(DEST/'traces'/group/(k+'.json'))['records']
        alt={}
        for kind in ['full','local','off']:
            try:rows=one(c,group,k,configs[expert(k)],kind)
            except KeyError as e:
                print('No replay for',k,kind,e)
                raise
            if kind=='full':
                assert len(a)==len(rows)
                assert all(p[j]==v for r,p in zip(rows,a) for j,v in r.items())
            if any(r['stalled']!=p['stalled'] for r,p in zip(rows,a)):
                g,h=Gate(),Gate()
                diffs=[r['t'] for r,p in zip(rows,a) if g.due(p)!=h.due(dict(p,**r))]
                alt[kind]=dict(updated=rows,inquiries=diffs)
        if alt:changed[k]=alt
    print(group,Counter(method for v in changed.values() for method in v),
          'changed spatial queries',Counter(m for v in changed.values() for m,d in v.items() if d['inquiries']))
    (out/(group+'.json')).write_text(json.dumps(changed,allow_nan=False))

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('groups',nargs='+',choices=list(DATA))
    for g in cli.parse_args().groups:compare(g)
