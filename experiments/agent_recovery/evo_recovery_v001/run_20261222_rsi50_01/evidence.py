"""Build score-free reviewer views except for the episode success bit. Compute paired metrics separately."""
from collections import Counter
from statistics import mean
import json
from rules import HERE, OUT, IDS, h

read=h.full.read
update=h.full.update
BASE=OUT.parent/'run_20261218_native_repeat_01/round2'
SYMBOL={'forward':'F','left':'L','right':'R','stop':'S',None:''}

def extract(root):
    result=read(root/'result.json')
    memory=read(root/'memory.json')
    obs=[]; proposals={}; windows=[]; probes=[]; effects=[]
    with (root/'events.jsonl').open() as log:
        for line in log:
            e=json.loads(line)
            if e['kind']=='observation':
                assert len(obs)==e['frame']
                action=SYMBOL[e['executed']]
                obs.append(action.lower() if e['actor']=='external' else action)
            elif e['kind']=='proposal':
                p=e['plan']
                if e['option']=='native':
                    proposals[p['proposal_id']]=(p['instruction'],p['actions'])
                else:
                    probes.append([e['frame'],e['option'],p['instruction'],p['actions']])
            elif e['kind']=='expect':
                effects.append([e['frame'],e['actions'],e['expect']])
            elif e['kind']=='review':
                windows.append([e['end'],e['verdict'],int(e['alarm']),int(e['stop']),
                                int(e['during_recovery']),e.get('evidence'),e.get('fact','')])
    assert len(obs)==result['steps']+1
    decisions=[]
    for n,d in enumerate(result['decisions'],1):
        hand=d['handoff_at']
        end=d['until']
        start=d['effective_at']
        at=start if hand is None else hand
        old,pending=proposals[d['proposal']]
        actions=''.join(obs[at+1:end+1])
        option='EC' if d['option']=='E' else d['option']
        decisions.append(dict(number=n,mode=option,alarm=start,hand=hand,old=old,pending=pending,
            moved=len(d['moves']),target=d['target']['check'],why=d['reason'],cited=d['support'],
            rewrite=d.get('expert_input',{}).get('instruction'),preview=d.get('predicted_chunk'),
            expert_after=actions,until=end,another_takeover=any(
                later['option']!='A' for later in result['decisions'][n:]),
            control_s=round(d['control_seconds'],2)))
    assert sum(x['mode']!='A' for x in decisions)==result['takeovers']
    brief=dict(id=result['episode_id'],instruction=result['instruction'],success=result['success'],
               steps=result['steps'],external=result['external_moves'],windows=windows,decisions=decisions)
    details=dict(actions=''.join(obs),memory=memory,probes=probes,external_expectations=effects)
    return brief,details

def paired(dest):
    current=[]; baseline=[]; rows=[]
    for key in IDS:
        root=dest/'episodes'/('episode-'+key)
        if not (root/'scored.json').is_file():
            continue
        r=read(root/'result.json')
        b=read(BASE/root.name/'result.json')
        assert read(root/'scored.json')['id']==r['episode_id']==b['episode_id']==key
        assert r['seed']==b['seed']==100 and r['budget']==b['budget']==500
        assert r['instruction']==b['instruction'] and r['scene']==b['scene']
        current.append(r); baseline.append(b)
        rows.append(dict(id=key,seed=r['seed'],success=r['success'],spl=r['spl'],
                         native_success=b['success'],native_spl=b['spl'],takeovers=r['takeovers'],
                         external=r['external_moves'],seconds=r['seconds']))
    def score(items):
        return dict(n=len(items),success=sum(r['success'] for r in items),
                    sr=mean(r['success'] for r in items) if items else None,
                    spl=mean(r['spl'] for r in items) if items else None)
    return dict(current=score(current),native=score(baseline),
                saved=sum(r['success']>r['native_success'] for r in rows),
                harmed=sum(r['success']<r['native_success'] for r in rows),rows=rows)

def collect(dest):
    report=paired(dest)
    assert report['current']['n']==len(IDS)
    update(dest/'paired.json',report)
    briefs=[]; detail={}
    for key in IDS:
        brief,detail[key]=extract(dest/'episodes'/('episode-'+key))
        briefs.append(brief)
    actions=[d for b in briefs for d in b['decisions']]
    summary=dict(episodes=len(briefs),success=sum(b['success'] for b in briefs),
                 decisions=dict(Counter(d['mode'] for d in actions)),
                 takeovers=sum(d['mode']!='A' for d in actions),
                 repeat_takeover=sum(d['mode']!='A' and d['another_takeover'] for d in actions),
                 external_moves=sum(d['moved'] for d in actions),windows=sum(len(b['windows']) for b in briefs),
                 alarm_windows=sum(w[2] for b in briefs for w in b['windows']),
                 no_review_by_recovery=sum(not b['decisions'] for b in briefs),
                 failed_without_decision=[b['id'] for b in briefs if not b['success'] and not b['decisions']])
    update(dest/'evidence.json',dict(summary=summary,episodes=briefs))
    return summary,briefs,detail

if __name__=='__main__':
    import sys
    data=paired(OUT/('G'+str(int(sys.argv[1]))))
    print(json.dumps({k:v for k,v in data.items() if k!='rows'},ensure_ascii=False))
