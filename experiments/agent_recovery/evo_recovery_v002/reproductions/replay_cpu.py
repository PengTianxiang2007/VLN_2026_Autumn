"""Replay the exported updates and decisions. Python 3.9+ standard library only."""
from pathlib import Path
from hashlib import sha256
from collections import Counter, defaultdict
import csv
import json
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from core.evo_handback import DEFAULT, decide, load_state, next_block
from core.evo_handback_training import training_block
from core.evo_turnback import choice, arc
from core.evo_reconsider import policy as reconsider
from core import evo_abstain as admission
from core import evo_boundary as boundary


def read(p):
    return json.loads(p.read_bytes())


def check(ok,*message):
    if not ok:raise ValueError(' '.join(map(str,message)))


def digest(x):
    return sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def files():
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split('  ',1)
        p=ROOT/name
        check(p.is_file() and sha256(p.read_bytes()).hexdigest()==expected,'Corrupt',name)


def update(kind,data):
    if kind=='stop':
        import stop_check as module
    else:
        module={'angle':arc,'interface':choice,'release':reconsider,'abstain':admission,'boundary':boundary}[kind]
    state=module.empty()
    check(len(data)==4,kind,'expected four blocks')
    cumulative=0
    for k,d in enumerate(data):
        check(digest(state)==d['before'],kind,k,'input')
        signals=d['events']
        if kind=='angle':
            signals=[arc.experience(**event) for event in signals]
            new=arc.update(state,signals)
            preferred=str(arc.threshold(new))+'°'
        elif kind=='release':
            new=reconsider.update(state,signals)
            preferred=' '.join(c+'='+reconsider.greedy(new[c]) for c in reconsider.CONTEXTS)
        elif kind=='abstain':
            new=admission.update(state,signals)
            preferred=' '.join(c+'='+admission.prefer(new[c]) for c in admission.CELLS)
        elif kind=='stop':
            new=module.update(state,signals)
            preferred=' '.join(c+'='+a for c,a in module.decisions(new).items())
        elif kind=='boundary':
            check(len(signals)==len(d['tickets']),kind,k,'one ticket per condition')
            for (beta,arm,p6,_),ticket in zip(signals,d['tickets']):
                check(boundary.draw(state,beta,first=k==0,ticket=ticket)==(arm,p6),kind,k,'assigned arm')
            new=boundary.update(state,signals)
            preferred=''.join('H' if a==boundary.WARM else 'C' for a in boundary.fit(new))
        else:
            feedback=[]
            choose=training_block(state,k)
            for x in signals:
                q=choose(frame=x['frame'],correction=x['correction'],cutoff=x['cutoff'])
                check(q.sector==x['context'] and q.arm==x['arm'],k,'assignment')
                feedback.append((q,x['bit']))
            new=next_block(state,feedback)
            signals=[q.feedback(bit) for q,bit in feedback]
            preferred=' '.join(c+'='+choice.prefer(new[c]) for c in ('straight','turned'))
        cumulative+=len(signals)
        check(digest(signals)==d['signal'],kind,k,'feedback')
        check(digest(state)==d['before'] and digest(new)==d['after'],kind,k,'update')
        state=new
        print(f'{kind:10s}   G{k+1}    {len(signals):3d} new   {cumulative:3d} total    {preferred}')
    if kind in ('abstain','stop','boundary'):
        check(state==read(ROOT/'records'/(kind+'_G4.json')),kind,'G4')
    else:
        dest=DEFAULT if kind=='interface' else DEFAULT.with_name(('release_' if kind=='release' else '')+'G4.json')
        info=read(dest.with_suffix('.source.json'))
        check(info['sha256']==sha256(dest.read_bytes()).hexdigest() and digest(state)==info['policy'],kind,'G4')
        for step,original in zip(data,info['chain']):
            check([step[k] for k in ('before','signal','after')]==
                  [original[k] for k in ('input','signal','output')],kind,'published chain')
    return state


def make_decisions(bank,source):
    # No episode outcome is available to this function.
    out=[]
    for q in source:
        ctrl=decide(bank,frame=q['frame'],correction=q['correction'],cutoff=q['cutoff'])
        check(ctrl.arm==q['arm'] and ctrl.angle==q['angle'] and
              list(ctrl.slots)==q['slots'],'frozen decision mismatch',q['group'],q['eid'])
        out.append((q['group'],q['eid'],q['state'],ctrl.arm))
    check(len(out)==len(set(t[:3] for t in out)),'Duplicate decisions')
    return out


def adjudicate(plans):
    scores={}
    with (ROOT/'audit/cases.csv').open() as src:
        for r in csv.DictReader(src):
            k=(r['group'],r['eid'],r['condition'])
            check(k not in scores,'Duplicate endpoint',k)
            scores[k]=(int(r['success']),float(r['spl']))
    groups=defaultdict(list)
    for key,eid,view,pick in plans:
        prefix=view+'_' if view else ''
        out=scores[key,eid,prefix+pick]
        ref=scores[key,eid,prefix+'chosen' if view else 'live']
        check(out==ref,'selected endpoint mismatch',key,eid,view)
        groups[key].append((pick,*out))
    for key,items in sorted(groups.items()):
        n=len(items)
        counts=Counter(r[0] for r in items)
        s=sum(r[1] for r in items)
        mean=sum(r[2] for r in items)/n
        note=' (physical handoffs only)' if key.startswith('55/') else ''
        print(f'{key:17s}  history {counts["history"]:3d}/{n:<3d}   success {s}/{n} ({s/n:.1%})   SPL {mean:.4f}{note}')
    return scores


def online(bank,requests,scores):
    from sequential import Learner, METHODS, losses_to_switch
    controls={(q['group'],q['eid']):q['correction'] for q in requests if q['group'].startswith('55/')}
    print('Minimum further greedy failures to reverse each choice:',
          {z:losses_to_switch(s) for z,s in bank.items()})
    for stage,blocks in read(ROOT/'records/order.json').items():
        label='55/'+stage
        seen=[e for b in blocks for e in b]
        check(len(set(seen))==len(seen)==100,'Bad building order')
        results={}
        for name in METHODS:
            learner=Learner(bank,name)
            picks={}
            for block in blocks:
                # No outcome from this building is read until all decisions are committed.
                plans=[(e,learner.choose(controls[label,e])) for e in block if (label,e) in controls]
                picks.update({e:q['chosen'] for e,q in plans})
                learner.end_batch([(q['sector'],q['chosen'],scores[label,e,q['chosen']][0])
                                   for e,q in plans])
            actual=[scores[label,e,picks.get(e,'live')] for e in seen]
            check(actual==[scores['59/'+stage,e,name] for e in seen],'Delayed feedback',stage,name)
            results[name]=sum(s for s,_ in actual)
        print('Delayed feedback',stage,'verified successes per 100',results)


def verify_boundary(bank,scores):
    first=boundary.update(boundary.empty(),read(ROOT/'records/boundary.json')[0]['events'])
    pref=boundary.fit(first)
    final=boundary.fit(bank)
    pooled=boundary.WARM if sum(bank)>0 else boundary.COLD
    counts=Counter()
    seen=set()
    for group,e,state,beta in read(ROOT/'records/angles.json'):
        key=(group,e,state)
        check(key not in seen,'Duplicate boundary condition',key)
        seen.add(key)
        online=group.startswith('55/')
        prefix='' if online else state+'_'
        source=group if online else group+'/choice'
        if beta is None:
            check(online,'No angle',group,e)
            arms=['live']*4
        else:
            check(beta in boundary.ANGLES,'Bad angle')
            arms=[pref[beta//15],pooled,boundary.WARM if beta<=45 else boundary.COLD,final[beta//15]]
        for label,arm in zip(('first','pool','manual','final'),arms):
            check(scores[source,e,prefix+arm]==scores['60/'+group,e,prefix+label],
                  'Boundary selection',group,e,state,label)
        counts[group]+=1
    check(len(seen)==2*(39+48+63*3)+300,'Incomplete angle log')
    print('Verified one-switch decisions and outcomes',dict(counts))


def main():
    files()
    info=read(ROOT/'records/index.json')
    found={}
    for name in info['methods']:
        found[name]=update(name,read(ROOT/f'records/{name}.json'))
    if 'interface' in found:
        check(found['interface']==load_state(),'default release')
        requests=read(ROOT/'records/decisions.json')
        plans=make_decisions(found['interface'],requests)
        scores=adjudicate(plans)
        online(found['interface'],requests,scores)
        if 'boundary' in found:verify_boundary(found['boundary'],scores)
        print('Verified',len(plans),'frozen handoffs. Full task scores are in audit/verify.py.')
    print('All recorded updates match.')


if __name__=='__main__':main()
