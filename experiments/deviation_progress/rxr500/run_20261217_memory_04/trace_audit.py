"""Audit memory references against the prefix. Does not infer semantic correctness."""
from collections import Counter
from report import OUT,HERE,entries,panel,save,simple
import json,sys


def trace(phase,version):
    if phase=='heldF':
        import holdout
        assert holdout.SEALED.exists()
        holdout.check(version)
    results=[]
    for g,k,c in panel(phase):
        path=OUT/(version+'_'+phase)/(g+'_'+k)
        logs=[json.loads(s) for s in (path/'requests.jsonl').read_text().splitlines()]
        seq,m,_,_,_=entries(phase,version,g,k,c)
        counts=Counter(recordings=1,windows=len(seq),calls=0)
        actions=c['actions']
        bank={}
        proof=[]
        introduced=set()
        offset=0
        for i,(r,z) in enumerate(zip(seq,logs,strict=True)):
            s,e=r['start'],r['end']
            assert offset==s
            offset=e
            assert r['executed']==''.join('SFLR'[a] for a in actions[s:e])
            parts=z.get('parts',[z])
            counts['calls']+=len(parts)
            for part in parts:
                shown=part.get('frames',part.get('ids'))
                assert shown==sorted(set(shown)) and min(shown)>=0 and shown[-1]==e and len(shown)<=8
            frames=set(r['views'])
            if r['stop'] and i:
                assert r['proof']==proof and not r['forks']
                counts['end_only']+=1
                if len(parts)>1:
                    assert parts[0]['answer']=='A'
                    assert r['approach_views']==parts[-1]['frames']
                    counts['recheck']+=1
            else:
                counts['joint']+=1
                counts['valid_evidence']+=int(r['evidence'] in frames)
                assert r['evidence'] in frames or (r['verdict']=='unclear' and not r['fact'])
                if i:
                    counts['followup']+=1
                    prev=z['data'].get('prior')
                    if prev:
                        counts['read']+=1
                        counts['old_observation']+=bool(prev.get('last_fact'))
                        assert prev['last_fact']==seq[i-1]['fact']
                        assert prev['latest_fork']==(list(bank.values()) or [None])[-1]
                        f=prev['latest_fork']
                        if f:
                            counts['branch_read']+=1
                            counts['branch_frame']+=int(f['at'] in frames)
                            if f['choice']:
                                counts['resolved_read']+=1
                                counts['pair_read']+=int({f['at'],f['via']}<=frames)
                        if prev.get('proof'):
                            counts['progress_read']+=1
                            counts['progress_frame']+=prev['proof'][-1] in frames
            for f in r['forks']:
                at=f['at']
                assert at in frames
                assert len({x.strip() for x in f['exits'] if x.strip()})>=2
                if f['choice']:
                    assert 0<f['choice']<=len(f['exits'])
                    assert f['via']>at and f['via'] in frames and 1 in actions[at:f['via']]
                else:assert not f['via']
                if at in bank:
                    counts['old_at']+=1
                    counts['resolved_later']+=int(not bank[at]['choice'] and bool(f['choice']))
                else:
                    counts['new_from_older_frame']+=int(at<s)
                bank[at]=f
            new=r['proof']
            assert new==sorted(new) and len(new)<=len(m['progress']['goals'])
            for j,val in enumerate(new):
                assert val in frames or proof[j:j+1]==[val]
                introduced.add(val)
            counts['shortened']+=len(new)<len(proof)
            counts['replaced']+=int(any(x!=y for x,y in zip(proof,new)))
            counts.update(r['errors'])
            proof=new
        p=m['progress']
        assert list(bank.values())==m['spatial'] and p['instruction']==c['instruction']
        assert p['proof']==proof and (not proof or set(proof)<=introduced)
        assert p['current']==(len(proof)+1 if len(proof)<len(p['goals']) else None)
        counts['with_fork']+=bool(bank)
        counts['forks']+=len(bank)
        counts['choices']+=sum(bool(f['choice']) for f in bank.values())
        counts['same_options']+=sum(x['exits']==y['exits'] for x,y in zip(m['spatial'],m['spatial'][1:]))
        counts['all_goals_claimed']+=p['current'] is None
        counts['no_proof']+=not proof
        counts['goals']+=len(p['goals'])
        counts['supported']+=len(proof)
        counts['unreviewed_tail']+=len(actions)-int(actions[-1]==0)-offset
        results.append(counts)
    return sum(results,Counter())


def main(target,phases,versions):
    stats={v:sum((trace(p,v) for p in phases),Counter()) for v in versions}
    fields=sorted(set().union(*stats.values()))
    save(HERE/(target+'_trace.csv'),[dict(version=v,**{k:c[k] for k in fields}) for v,c in stats.items()])
    for v,c in stats.items():
        print(v,'recordings',c['recordings'],'reads',c['read'],'paths',c['forks'],c['choices'],
              'visually paired',c['pair_read'],'progress frames',c['progress_frame'],
              'factual citations',c['valid_evidence'],'/',c['joint'])


if __name__=='__main__':
    main(sys.argv[1],sys.argv[2].split('+'),sys.argv[3:])
