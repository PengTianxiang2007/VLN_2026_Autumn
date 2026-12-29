"""Joint audit of naturally reached states and their paired navigation outcomes."""
from collections import Counter
import csv
from deploy import (ROOT,OUT,HERE,PREVIOUS,SPLITS,ARMS,COLD,WARM,REFS,digest,read,episode,
                    design,approved,check,rows,fixed,resolve,identity,hash_json)
from score_frozen import geometry,route_stat
from relapse import yaw_error
from paired import describe,compare,table,compact,project,dump
from geometry import Walker

ALL=('live','native','clear','ninety',*ARMS,'manual','pooled')


def original(s,key):
    return s['outcomes'][s['aliases'].get(key,key)]


def agreement(s,old):
    keys=('seed','eid','instruction','t','alarm','prefix','prefix_actions','rewind','b')
    matches=dict(prefix_match=int(all(s[k]==old[k] for k in keys)),
                   pending_match=int(s.get('pending')==old.get('pending')),
                   monitor_match=int(s['checks']==old['checks']))
    a,b=s['live'],original(old,'ninety')
    matches.update(physical_match=int(all(a.get(k)==b.get(k) for k in ('moves','handback','start_hash'))))
    matches['aligned']=int(all(matches.values()))
    return matches


def record(meta,bank,policy,ep,w,prior):
    stage,e=meta['block'],meta['eid']
    d=episode(stage,e)
    s=read(d/'scored.json')
    assert s['seal']==digest(HERE/'decision.json')
    assert s['eid']==e and s['block']==stage and s['instruction']==ep['instruction']['instruction_text']
    assert digest(d/s['stamp'])==s['stamp_digest'] and (d/s['archive']).is_file()
    assert all(s[k]==val for k,val in read(d/s['stamp']).items())
    live_stamps=list(d.glob('live-*.json'))
    assert read(d/'live_identity.json')==identity(s)
    assert all(identity(read(p))==identity(s) for p in live_stamps)
    assert s['started']>=read(HERE/'published.json')['utc']
    check(s,bank)
    y=s['live']
    if s['alarm']:
        assert read(d/'commit.json')==dict(frame=y['handback'],correction=s['plan'],sector=y['sector'],
             angle=y['angle'],arm=y['selected'],slots=y['slots'],start_hash=y['start_hash'])
    else:assert not (d/'commit.json').exists()
    for i,v in enumerate(s['checks']):
        avg=sum(z['score'] for z in s['checks'][max(0,i-2):i+1])/min(3,i+1)
        assert avg==v['risk'] and v['alarm']==(v['risk']>2.54)==(s['alarm'] and i==len(s['checks'])-1)
    assert s['seed']==int(meta['seed'])==100 and y['scene']==meta['scene']
    old=read(fixed.folder(stage,e)/'scored.json')
    assert old['eid']==e and old['seed']==100 and old['instruction']==s['instruction']
    assert (old['t'],old['prefix_actions'])==(len(old['prefix_actions']),original(old,'native')['actions'][:old['t']])
    matches=agreement(s,old)
    selected=y['selected']
    t,h=s['t'],y['handback']
    physical=int(bool(s['plan']))
    tag=y.get('sector')
    choice='A' if not s['alarm'] else selected if physical else 'D'
    row=dict(meta,seed=100,alarm=int(s['alarm']),takeovers=int(s['alarm']),physical=physical,
          t=t,h=h,b=s['b'],moves=y['moves'],total_moves=y['moves'],plan=s['plan'],choice=choice,
          sector=tag,net_after_forward=y.get('angle'),elapsed=s['elapsed'],monitor_seconds=s['monitor_seconds'],
          calls=s['prefix_calls']+y['calls'],judge_calls=len(s['checks']),handback_seconds=s['takeover_seconds'],
          steps=y['steps'],total=s['total'],n_controls=len(s['controls']),control_calls=sum(v['calls'] for v in s['controls'].values()),
          control_seconds=sum(v['including_restore'] for v in s['controls'].values()),
          control_steps=sum(v['steps'] for v in s['controls'].values()),
          replay_prefix_steps=t*len(s['controls']),control_moves=sum(v['moves'] for v in s['controls'].values()),
          live_stamps=len(live_stamps),failed_seconds=sum(read(p)['elapsed'] for p in d.glob('failure-*.json')),
          archives=len(list(d.glob('events-*.tar.gz'))),retries=len(list(d.glob('failure-*.json'))),
          sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None,**matches)
    v={key:original(old,key) for key in ('native','clear','ninety')}
    assert v['native']['success']==int(prior['native']) and v['native']['spl']==float(prior['native_spl'])
    assert v['ninety']['success']==int(prior['ninety']) and v['clear']['success']==int(prior['clear'])
    for name,item in v.items():
        assert item['episode_id']==e and item['scene']==row['scene']
        row[name+'_moves']=item['moves']
        row[name+'_takeovers']=int(old['alarm'] and name!='native')
        row[name+'_elapsed']=item.get('elapsed')
    manual=policy['manual'][tag] if physical else choice
    pooled=policy['pooled'] if physical else choice
    v.update({a:resolve(s,a) for a in ARMS})
    v.update(live=y,manual=resolve(s,manual),pooled=resolve(s,pooled))
    assert (not physical or policy['choices'][tag]==choice)
    row.update(manual_arm=manual,pooled_arm=pooled,eligible=0,returned=0)
    for a in ALL:
        q=v[a]
        row.update({a:q['success'],a+'_spl':q['spl'],a+'_steps':q['steps'],
                    a+'_budget':int(q['steps']==500)})
    trials=[]
    for label,q in [(choice,y),*s['controls'].items()]:
        assert q['scene']==row['scene'] and q['episode_id']==e
        g,xyz=geometry(w,ep,s,q)
        if label==choice and physical:
            row.update(g)
            _,arc=project(xyz[h],ep['reference_path'])
            angle=yaw_error(ep,q['actions'][:h],xyz[h],arc)
            row['actual_heading']=angle
            row['angle_correct']=int((angle<=45)==(tag=='straight')) if angle is not None else None
        if not physical:
            assert not g
        else:
            assert g['eligible']==row['eligible'] and g['returned']==row['returned']
            assert q['start_hash']==y['start_hash'] and len(q['slots'])==(0 if label==COLD else 8)
        trials.append(dict(block=stage,eid=e,seed=100,scene=row['scene'],role=label,chosen=int(label==choice),
             native=row['native'],native_spl=row['native_spl'],sol_full=None,sol_full_spl=None,
             sol_full_seconds=None,sol_full_moves=None,success=q['success'],spl=q['spl'],
             takeovers=row['takeovers'],moves=q['moves'],total_moves=q['moves'],steps=q['steps'],
             seconds_since_takeover=s['takeover_seconds'] if label==choice else q['elapsed'],
             seconds_with_prefix=s['elapsed'] if label==choice else q['including_restore'],
             calls=q['calls'],initial=''.join(k[0].upper() for k in q.get('initial',[])),
             policy_selected=q['selected'],executed_input=q['executed_input'],
             slot_ids=' '.join(map(str,q['slots'])),source_frames=' '.join(map(str,q['source_frames'])),
             source_hashes=' '.join(q['source_hashes']),eligible=g.get('eligible'),resume16=g.get('resume')))
    return row,trials


def primary(data):
    if not data:return {}
    result={a:compare(data,a,'live',ci=True) for a in REFS}
    for key in ('p_scene','p_episode'):
        prev=0.
        for i,(p,a) in enumerate(sorted((result[a][key],a) for a in REFS)):
            prev=max(prev,min(1.,p*(len(REFS)-i)))
            result[a][key+'_holm']=prev
    return result


def describe_subset(data):
    if not data:return dict(n=0)
    physical=[v for v in data if v['physical']]
    known=[v for v in physical if v['angle_correct'] is not None]
    names={'manual':lambda v:v['manual_arm'],'pooled':lambda v:v['pooled_arm']}
    return dict(n=len(data),scores={a:describe(data,a) for a in ALL},
            primary=primary(data),more={a:compare(data,a,'live') for a in ('clear','ninety','pooled')},
            paths={a:route_stat(data,a) for a in REFS},choices=Counter(v['choice'] for v in data),
            differing={**{a:sum(v['choice']!=a for v in physical) for a in ARMS},
                    **{a:sum(v['choice']!=fn(v) for v in physical) for a,fn in names.items()}},
            contexts=Counter(v['sector'] for v in physical),heading_known=len(known),
            heading_correct=sum(v['angle_correct'] for v in known))


def summary(rows):
    ans={'all':describe_subset(rows)}
    for name in ('alarm','physical','eligible','aligned'):
        ans[name]=describe_subset([v for v in rows if v[name]])
    ans.update(mismatched=[v['eid'] for v in rows if not v['aligned']],
           costs={k:sum(v[k] or 0 for v in rows) for k in ('elapsed','takeovers','total_moves',
                'steps','monitor_seconds','judge_calls','calls','control_calls','control_seconds',
                'handback_seconds','total','control_steps','control_moves','replay_prefix_steps',
                'archives','retries','live_stamps','failed_seconds')})
    return ans


def main():
    assert (PREVIOUS/'summary.json').exists()
    assert all((episode(r['block'],r['eid'])/'scored.json').exists() for r in rows())
    bank,policy=approved()
    assert design()==read(HERE/'design.json') and policy==read(HERE/'decision.json')
    snapshots=[]
    for stage in SPLITS:
        j=read(OUT/stage/'launch.json')
        assert j['protocol']['seal']==digest(HERE/'decision.json') and j['protocol']['policy']==hash_json(bank)
        snapshots.append(j['snapshot'])
    assert all(s==snapshots[0] for s in snapshots)
    assert all(digest(ROOT/k)==v for k,v in snapshots[0].items())
    with (PREVIOUS/'paired.csv').open() as f:
        prior={(r['block'],r['eid']):r for r in csv.DictReader(f)}
    assert len(prior)==300
    tasks=fixed.task_list()[0]
    long=fixed.db()
    w=Walker(ROOT)
    report,records,trials={},[],[]
    for stage in SPLITS:
        data=[]
        for meta in rows(stage):
            e=meta['eid']
            ep=(long if stage=='rxr' else tasks)[e]
            r,a=record(meta,bank,policy,ep,w,prior[stage,e])
            data.append(r)
            trials.extend(a)
        records.extend(data)
        res=report[stage]=summary(data)
        print(stage,'mismatch',res['mismatched'],'cost',res['costs'])
        print(*(a+' '+compact(res['all']['scores'][a]) for a in ALL))
        print('adjusted',{a:v['p_scene_holm'] for a,v in res['all']['primary'].items()})
    table(HERE/'paired.csv',records)
    table(HERE/'arms.csv',trials)
    dump(HERE/'summary.json',report)


if __name__=='__main__':main()
