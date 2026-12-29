"""Choose a small second panel on development and A/B before the E replication."""
import sys
from cohorts import (HERE,OUT,ROOT,SAMPLE,PREVIOUS,PREVIOUS_OUT,GUARD,read,
                     sha,now,once,capture_sources)
from choices import profile, alarm
from runtime import combined
import data_options
import release
import evaluate_profiles


def panel(old):
    policies={v:old[v] for v in ('v58','v72','v82','v84','v100','v101','v102')}
    entries=[]
    def add(version,label,asena,stream):
        source=old[asena]['asena']
        other=old[stream]['streamvln'] if isinstance(stream,str) else stream
        entry=dict(asena=source,streamvln=other)
        assert version not in policies and entry not in policies.values()
        policies[version]=entry
        entries.append(dict(id=version,label=label,asena=asena,streamvln=stream))
    add('v105','顺序地标复核与连续分段证据','v102','v84')
    add('v106','阶段复核与 v82 保守分段判断','v101','v82')
    add('v107','多窗分段确认并核实提前停止','v102',profile('consecutive',2,'verified',1.5))
    add('v108','仅对原有强警补查路线','v101',profile('route_agreement',1,'supported',1.5))
    add('v109','允许新的强分段矛盾提前报警','v102',profile('fresh_segment',1,'pending',1.5))
    add('v110','联合分段和路线证据，过滤停步疑点','v101',profile('route_agreement',1,'verified',1.5))
    add('v111','连续强警才报，减少复核','v84',profile('successive_strong',1,'short',1.5))
    add('v112','限制途中强警和终点误报','v104',profile('v82',1.5,'supported',1.5))
    add('v113','多窗与路线复核联合确认','v102',profile('two_sources',1,'pending',1.5))
    add('v114','重复提示与近期停步分歧','v104',profile('segment_vote',1,'pending',1.5))
    return policies,entries


def sources(previous):
    prior=read(previous)
    sources=prior['sources'].copy()
    for p,h in sources.items():
        assert sha(ROOT/p)==h,p
    assert read(SAMPLE)['capture_hashes']==capture_sources()
    inputs=[*HERE.glob('*.py'),SAMPLE,HERE/'selection.json',HERE/'screened_metrics.csv',
            HERE/'overlap_flags.json',previous,PREVIOUS/'paired_metrics.csv']
    sources.update({str(p.relative_to(ROOT)):sha(p) for p in inputs})
    return sources


def verify_prefix(policies):
    from compare_prefix import archive
    from observations import observe
    # This process is exclusively for checking the old development material.
    evaluate_profiles.OUT=PREVIOUS_OUT
    for group in ['dev','a','b','validation']:
        n=0
        for i,h,c,e in data_options.sample(group):
            k=i['key']
            who=i['expert']
            if group=='validation':
                blob=read(PREVIOUS_OUT/'readings'/(k+'.json'))
                replay=evaluate_profiles.Archive(k,blob['phases'])
            else:
                replay=archive(k,group)
            seq=list(observe(h,c,e))
            seen=set()
            for version,entry in policies.items():
                p=entry[who]
                key=tuple(sorted(p.items()))
                if key in seen:
                    continue
                seen.add(key)
                record=replay.run(c,h,e,p)
                assert record['alarms']==[j for j,x in enumerate(seq) if alarm(x,p)],(version,k)
                assert record['watch']==[j for j,x in enumerate(seq) if x['base'] or alarm(x,p)]
            n+=1
        print(now(),'prefix agreement',group,n)


def freeze(lock):
    previous=PREVIOUS/'frozen.json'
    assert not (HERE/'frozen.json').exists()
    assert not (OUT/'json_pass').exists()
    policies,entries=panel(read(previous)['policies'])
    # Use only old validation A (ASENA), A/B (StreamVLN) and OpenNav here.
    # The known aggregate D outcome informed the new rule families. The fresh
    # E sample is completely absent from development and this selection.
    data_options.HERE=PREVIOUS
    data_options.OUT=PREVIOUS_OUT
    rows=release.evaluate(['dev','a','b','validation'],policies)
    for name in policies:
        data=[r for r in rows if r['version']==name]
        print(name,' '.join('%s/%s'%(r['hit'],r['alert']) for r in data))
        if name in {r['id'] for r in entries}:
            assert all(r['meets_limit'] for r in data),name
            assert all(r['hit']>=(15 if r['expert']=='asena' else 33) for r in data
                       if r['group']=='dev'),name
    if not lock:
        return
    verify_prefix(policies)
    scope=('Use observed D aggregates to keep procedures conservative on StreamVLN. '
           'D scores for newly assembled versions are retrospective. '
           'Require success alarms strictly below 20 percent per expert on new E. '
           'Report A/B, D and E separately. Keep all failures of the threshold visible.')
    once(HERE/'selection.json',dict(choices=entries,pre_test_primary='v105',scope=scope))
    once(HERE/'overlap_flags.json',dict(plan=sha(SAMPLE),excluded={},
         purpose='Repeated routes including reversed paths were excluded at sampling.'))
    jobs=combined([q for v in policies.values() for q in v.values()])
    once(HERE/'frozen.json',dict(locked_at=now(),scope=scope,policies=policies,features=jobs,
         pre_test_primary='v105',sources=sources(previous),plan=sha(SAMPLE),
         guard=sha(GUARD/'locked.json'),model='Qwen3.8-27B-FP8',
         navigation_seed=100,supervisor_seed=2,temperature=0))
    print(now(),'locked',sha(HERE/'frozen.json'),jobs)


if __name__=='__main__':
    freeze(sys.argv[1:]==['lock'])
