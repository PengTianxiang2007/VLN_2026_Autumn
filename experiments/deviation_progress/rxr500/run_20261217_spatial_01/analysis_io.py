"""Logit replays for development and validation. Load outcomes only after inference."""
from pathlib import Path
from collections import Counter
import csv,json
from sources import DEST, LABELS, fronts, read, expert, HERE, ablated
from detector import annotate,any_question,can_change
from inquiry import Gate,query,request_hash


def load(group,arm='spatial',mode='local'):
    answers=DEST/'answers'/arm/group if arm else None
    records={}
    for k,c in fronts(group):
        item=read(DEST/'traces'/group/(k+'.json'))
        m=item['memory']
        item['records']=ablated(group,k,item['records'],mode)
        gate=Gate()
        past=[]
        for r in item['records']:
            annotate(r,past,c['actions'][:r['t']])
            past.append(r)
            r['extra']=None
            r['cost']=0.
            r['eligible']=gate.due(r)
            if arm is None or not r['eligible'] or (group!='open' and not any_question(r)):continue
            t=r['t']
            path=answers/f'{k}-{t}.json'
            a=read(path)
            ids,prompt,ctx=query(r,m['visits'],m['clauses'],c['actions'][:t],arm)
            assert a['t']==t and request_hash(c['instruction'],ids,prompt,ctx)==a['fingerprint']
            r['extra']=a['margin']
            req=[json.loads(line) for line in path.with_suffix('.jsonl').read_text().splitlines()]
            assert req[-1]['ids']==ids and req[-1]['context']==ctx and 'error' not in req[-1]
            r['cost']=sum(q['seconds'] for q in req)
        records[k]=item['records']
    return records


def labels(group):
    with LABELS[group].open() as f:
        return {r['key']:r for r in csv.DictReader(f) if r['version']=='v106'}


def pairs(group,records,policy):
    decisions={}
    originals={}
    for k,rs in records.items():
        originals[k]=read(DEST/'traces'/group/(k+'.json'))['records']
        choices=[policy(r,expert(k)) for r in rs]
        parent=next((r for r in originals[k] if r['alarm']),None)
        first=next((r for r,d in zip(rs,choices) if d['alarm']),None)
        early=any(not r['stop'] and d['alarm'] for r,d in zip(rs,choices))
        decisions[k]=dict(key=k,expert=expert(k),parent=parent['t'] if parent else None,
          first=first['t'] if first else None,alarm=int(bool(first)),early=int(early),
          parent_early=int(bool(parent and not parent['stop'])),
          wide=int(any(d['wide'] for d in choices)),reason=next((d['reason'] for d in choices if d['alarm']),''),
          extra=sum(r['extra'] is not None for r in rs),seconds=round(sum(r['cost'] for r in rs),4))
    refs=labels(group)
    assert set(refs)==set(decisions)
    for k,d in decisions.items():
        truth=refs[k]
        assert d['parent']==int(truth['first'] or 0) or (not truth['first'] and d['parent'] is None)
        assert d['parent_early']==int(truth['early'])
        d.update(success=int(truth['success']),scene=truth['scene'],episode=truth['episode'],spl=float(truth['spl']))
    return list(decisions.values())


def score(rows):
    bad=[r for r in rows if not r['success']]
    good=[r for r in rows if r['success']]
    total=lambda k,s:sum(r[k] for r in s)
    return dict(n=len(rows),fail=len(bad),success=len(good),hit=total('alarm',bad),alert=total('alarm',good),
                early_hit=total('early',bad),early_alert=total('early',good),wide_hit=total('wide',bad),
                wide_alert=total('wide',good),extra=total('extra',rows),seconds=round(total('seconds',rows),2),
                spl=round(total('spl',rows)/len(rows),5))


def save(path,rows):
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
