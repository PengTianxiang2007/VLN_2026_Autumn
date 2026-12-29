"""Score all precommitted transfer decisions. The holdout stays closed until all 100 are scored."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import argparse
import gzip
import json
import os
from pathlib import Path
from statistics import mean
import sys
import tarfile

from run import STAGES,HERE,OUT,ROOT,groups,checkpoint,read
from core.evo_handoff.rules import update,choose,feedback_record,best_fixed
from core.evo_continuation.episode import hash_json
from core.evo_recovery.m192_memory import history, junctions
sys.path.insert(0,str(HERE.parent))
from paired import compare,describe,dump,table,compact

ASSET=Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets/StreamVLN'
MAIN=['native','static','online','fixed','terminal','text','physical_text','physical_state']


def load_records(out=OUT,blocks=None,stages=STAGES,blind=True):
    blocks=groups() if blocks is None else blocks
    chunks=[]
    for k,group in enumerate(stages):
        folders=[out/group/('episode-'+i) for i in blocks[k]]
        complete=[p for p in folders if (p/'scored.json').is_file()]
        if blind and group=='holdout' and len(complete)<len(folders):
            print('holdout locked',len(complete),'of',len(folders))
            break
        if not complete:break
        rows=[read(p/'scored.json') for p in complete]
        for p,s in zip(complete,rows):
            assert p.name=='episode-'+s['eid'] and s['block']==group
        chunks.append(list(zip(complete,rows)))
    return chunks


def replay_updates(chunks):
    memory={}
    controls=None
    data=[]
    for i,chunk in enumerate(chunks):
        assert read(checkpoint(i))==memory
        for folder,s in chunk:
            assert hash_json(memory)==s['policy_digest']
            if s['context']:
                assert s['choice']==choose(s['context'],s['available'],memory)
                assert s['default']==choose(s['context'],s['available'],{})
            else:assert s['choice']==s['default']=='A'
        if i<2:
            data.extend(s for _,s in chunk)
            memory=update(memory,[feedback_record(s) for _,s in chunk if s['context']])
            if checkpoint(i+1).exists():
                assert read(checkpoint(i+1))==memory
                if i==1:
                    controls=read(OUT/'controls.json')
                    assert controls['development_ids']==[s['eid'] for s in data]
                    assert controls['policy']==hash_json(memory)
                    assert controls['fixed']==best_fixed(data)
                    assert controls['terminal']==update({},[feedback_record(s) for s in data if s['context']],feedback=False)
    return controls


def audit(folder,s,arm):
    with tarfile.open(folder/s['archive'],'r:') as tar:
        def stream(key):
            return [json.loads(line) for line in tar.extractfile(key)]
        log=stream('events.jsonl')
        bank=json.load(tar.extractfile('memory.json'))
        assert hash_json(bank)==s['monitor_digest']
        assert bank['progress']['instruction']==s['instruction']
        extra=[]
        tail=None
        if s['context'] is not None:
            lock=json.load(tar.extractfile('lock.json'))
            assert all(s[k]==v for k,v in lock.items())
            extra=stream(arm+'/events.jsonl')
            if arm!='A':
                start=next(e['seconds']-e['elapsed'] for e in reversed(log)
                           if e['kind']=='inference' and e['job']=='assess')
                tail=round(s['prefix_seconds']-start+s['outcomes'][arm]['seconds'],3)
            for a in ('C','T'):
                if a in s['outcomes']:
                    assert s['outcomes'][a]['command'].strip().endswith(bank['progress']['goals'][-1])
        events=log+extra
        images=[e for e in events if e['kind']=='observation' and e['frame']]
        assert ''.join(e['executed'][0].upper() for e in images)==s['outcomes'][arm]['actions']
        assert sum(e['actor']=='external' for e in images)==s['outcomes'][arm]['moves']
        calls=[e for e in events if e['kind']=='inference']
        assert [e['job'] for e in calls]==s['jobs']+s['outcomes'][arm]['jobs']
        for e in calls:
            if e['job']=='invalid_response':continue
            assert 1<=len(e['frames'])<=8 and 0<=min(e['frames'])<=max(e['frames'])<=e['frame']
            if isinstance(e.get('data'),dict):
                assert not ({'episode_id','scene','goal_dist','success','spl','reference_path'}&set(e['data']))
        return dict(takeover_seconds=tail,reviews=len(history(bank)),forks=len(junctions(bank)),
                    goals=len(bank['progress']['goals']),terminal_clause=bank['progress']['goals'][-1]
                    if bank['progress']['goals'] else None,
                    tokens=sum((e.get('usage') or {}).get('total_tokens',0) for e in calls),
                    vlm_seconds=round(sum(e['elapsed'] for e in calls),3))


def collect(folder,s,task,controls,with_trace):
    eid=s['eid']
    arms=s['outcomes']
    a=s['choice']
    event=s.get('first',{})
    ctx=s['context']
    assert a==list(arms)[0] and set(arms)==set(s['available']) and 'A' in arms
    assert str(task['episode_id'])==eid and (s['expert'],s['seed'],s['budget'])==('streamvln',100,500)
    assert s['instruction']==task['instruction']['instruction_text']
    scene=Path(task['scene_id']).stem
    def fallback(k):return k if k in arms else ('C' if 'C' in arms else 'A')
    labels=dict(native='A',static=s['default'],online=a,text=fallback('C'),
                physical_text=fallback('T'),physical_state=fallback('K'))
    if controls:
        labels.update(fixed=fallback(controls['fixed']),
                      terminal=choose(ctx,s['available'],controls['terminal']) if ctx else 'A')
    q=arms[a]
    jobs=s['jobs']+q['jobs']
    row=dict(eid=eid,seed=s['seed'],block=s['block'],scene=scene,choice=a,default=s['default'],
             fixed_choice=labels.get('fixed'),terminal_choice=labels.get('terminal'),context=ctx,
             changed=int(a!=s['default']),alerts=s['alerts'],opportunity=int(bool(ctx)),
             physical_available=int('T' in arms),takeovers=int(a!='A'),
             first_at=event.get('frame'),anchor=event.get('anchor'),next=event.get('next'),
             original_plan=''.join(v[0].upper() for v in s.get('pending',[])),
             action=event.get('direction'),back=len(event.get('back',[])),steer=len(event.get('steer',[])),
             handback=q['handback'],moves=q['moves'],steps=q['steps'],local=q['local'],
             expert_calls=s['calls']+q.get('extra_expert_calls',0),
             decision_calls=len(jobs)-jobs.count('verify'),verify=jobs.count('verify'),
             vlm_total=len(s['jobs'])+sum(len(v['jobs']) for v in arms.values()),
             n_arms=len(arms),experiment_seconds=round(s['experiment_seconds'],3),
             retries=len(list(folder.glob('failure-*.json'))),started=s['started'],ended=s['ended'],
             sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
    for k,b in labels.items():
        row[k]=arms[b]['success']
        row[k+'_spl']=arms[b]['spl']
        row[k+'_moves']=arms[b]['moves']
    for k,v in arms.items():
        assert (v['episode_id'],v['scene'])==(eid,scene)
        assert len(s['prefix_actions'])==s['steps'] and v['actions'].startswith(s['prefix_actions'])
        if ctx:assert v['handback']==s['steps']+v['moves']
        assert 0<=v['moves']<=64 and (v['moves']>0)==(k in ('K','T'))
        row[k]=v['success']
        row[k+'_spl']=v['spl']
        row[k+'_local']=v['local']
        row[k+'_moves']=v['moves']
        row[k+'_steps']=v['steps']
        row[k+'_plan']=''.join(u[0].upper() for u in v.get('initial',[]))
    if 'K' in arms:
        assert arms['K']['visual_gap']==arms['T']['visual_gap']
        h=arms['K']['handback']
        assert h==arms['T']['handback'] and arms['K']['actions'][:h]==arms['T']['actions'][:h]
        row['return_mae']=arms['K']['visual_gap']
        row['trim']=arms['K']['boundary_trim']
    if with_trace:row.update(audit(folder,s,a))
    return row


def summary(rows):
    if not rows:return dict(n=0)
    info=dict(n=len(rows))
    for label in MAIN:
        if label in rows[0]:
            info[label]=describe(rows,label)
            if label!='online':info['vs_'+label]=compare(rows,label,'online',ci=label in ('static','native','fixed'))
    info['static_vs_native']=compare(rows,'native','static')
    info['paired_physical']=compare([r for r in rows if r['physical_available']],'T','K',ci=True)
    info['text_on_accepted']=compare([r for r in rows if r['opportunity']],'A','C')
    info['contexts']=Counter(r['context'] for r in rows if r['context'])
    info['choices']=Counter(r['choice'] for r in rows)
    info['passed']=Counter(str(r['local'])+'_'+str(r['online']) for r in rows if r['takeovers'])
    info['changed_only']=compare([r for r in rows if r['changed']],'static','online')
    info['warnings']=sum(r['alerts']>0 for r in rows)
    info['retrace_selected']=sum(r['choice'] in ('T','K') and r['back']>0 for r in rows)
    info['physical']=sum(r['moves']>0 for r in rows)
    for field in ('takeovers','moves','opportunity','changed','steps','expert_calls','decision_calls','verify',
                  'vlm_total','tokens','vlm_seconds','n_arms','experiment_seconds','retries','reviews','forks'):
        if field in rows[0]:info[field]=dict(total=sum(r[field] for r in rows),mean=mean(r[field] for r in rows))
    return info


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--trace',action='store_true')
    args=p.parse_args()
    chunks=load_records()
    controls=replay_updates(chunks)
    tasks={str(e['episode_id']):e for e in json.load(gzip.open(ASSET/'r2r/val_unseen/val_unseen.json.gz'))['episodes']}
    full=sum(map(len,chunks))==197
    def work(item):
        folder,s=item
        return collect(folder,s,tasks[s['eid']],controls,full or args.trace)
    with ThreadPoolExecutor(4) as pool:rows=list(pool.map(work,sum(chunks,[])))
    if not rows:return
    info={}
    for group in ('first','second','development','holdout'):
        sub=[r for r in rows if r['block']==group or (group=='development' and r['block']!='holdout')]
        if not sub:continue
        v=summary(sub)
        info[group]=v
        print(group,*(k+' '+compact(v[k]) for k in MAIN if k in v),'changed',v['changed']['total'])
    dest=HERE if full else OUT
    table(dest/'paired.csv',rows)
    dump(dest/'summary.json',info)


if __name__=='__main__':main()
