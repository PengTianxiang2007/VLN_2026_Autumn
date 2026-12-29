"""Audit physical equivalence and input addresses before scoring the recipient."""
from collections import Counter
import gzip
import json
import math
from statistics import mean

from recipient import (OUT,HERE,ROOT,STATES,ARMS,ANGLE,engine,dev,mid,read,digest,
                       payload,text,suffix,validate)
from score_interface import cross,holm,LABELS
from paired import table,dump,describe,compact,project
from geometry import Walker


def verify_frames(q,h,arm):
    if arm=='original':
        assert q['frames']==[h+6] and not q['inputs']
        return []
    assert len(q['frames'])==8 and q['inputs']
    results=[]
    for idx,p in enumerate(q['inputs']):
        assert p['sources']==engine.sources(p['slots'],h,arm)
        def actual(x):return x if x<h else x+6
        slots=list(map(actual,p['slots']))
        source=list(map(actual,p['sources']))
        assert slots[-1]==source[-1] and all(0<=x<h or x>=h+6 for x in slots+source)
        assert all(x==y or (arm=='repeat' and x<h and y==h+6) for x,y in zip(slots,source))
        if not idx:assert slots==q['frames']
        results.append(dict(state=q['state'],arm=arm,eid=q['episode_id'],seed=100,call=idx,
                     current=slots[-1],slots=' '.join(map(str,slots)),images=' '.join(map(str,source))))
    return results


def differentials(records):
    answer={}
    for source in ('asena','stream'):
        a,b=('history','original') if source=='asena' else ('stream_history','stream_original')
        answer[source]=records[a]-records[b]
    return answer


def summarize(rr,conditions,states):
    group=[c for c in conditions if c['state'] in states]
    assert len(group)==2*len(rr)==len(set((c['eid'],c['state']) for c in group))
    by_key={(r['eid'],r['state']):r for r in group}
    data=[]
    for record in rr:
        e=record['eid']
        a,b=[by_key[e,st] for st in states]
        row=dict(eid=e,scene=record['scene'])
        for suff in ('','_spl'):
            for field in LABELS:
                row[field+suff]=mean(v[field+suff] for v in (a,b))
            for x,key in ((a,'nearer'),(b,'farther')):
                row[key+suff]=x['history'+suff]-x['original'+suff]
        data.append(row)
    results={a:cross.crossover(data,'chosen',a) for a in LABELS if a!='chosen'}
    orient={}
    for st in states:
        items=[d for d in group if d['state']==st]
        switches=Counter()
        for item in items:
            v=differentials(item)
            switches[f"{v['stream']:+d}|{v['asena']:+d}"]+=1
        orient[st]=dict(scores={a:describe(items,a) for a in LABELS},flips=switches,
                    first={a:sum(d[a+'_forward'] for d in items) for a in ARMS},
                    progress16={a:sum(d[a+'_progress16'] for d in items) for a in ARMS})
    return dict(paired=results,interaction=cross.crossover(data,'nearer','farther'),
                scores={a:describe(group,a) for a in LABELS},direction=orient,
                holm={p:holm({k:results[k][p] for k in ARMS}) for p in ('p_scene','p_episode')},
                match_manual=sum(c['chosen_arm']==c['fixed_rule_arm'] for c in group),
                match_pooled=sum(c['chosen_arm']==c['pooled_arm'] for c in group),
                selected_external=sum(c['moves'] for c in group),
                selected_time=sum(c['since_takeover'] for c in group))


def compare_pose(q,old,h):
    assert q['correction']==old['correction'] and q['handback']==old['handback']==h
    xyz=old['xyz'][:h+1]
    assert len(xyz)==len(q['prefix'])==h+1
    err=max(map(math.dist,xyz,q['prefix']))
    x,y=q['point']['xyzw'],old['point']['xyzw']
    rot_err=min(math.dist(x,y),math.dist(x,[-z for z in y]))
    assert err<.002 and rot_err<.0001,(q['episode_id'],q['state'],err,rot_err)
    return err,rot_err


def main():
    assert (mid.PRIOR/'summary.json').is_file() and (mid.HERE/'summary.json').is_file()
    rows,_,seal=payload()
    for d,k in ((mid.PREVIOUS,'original'),(mid.OUT,'intermediate')):
        released=read(d/'published.json')
        assert released.get('choices',released.get('sha'))==digest(d/'choices.json')==seal[k]
        assert read(d/'launch.json')['protocol']['choices']==seal[k]
    assert seal==read(OUT/'choices.json')
    published=read(OUT/'published.json')
    launch=read(OUT/'launch.json')
    assert published['choices']==launch['protocol']['choices']==digest(OUT/'choices.json')
    assert all(digest(ROOT/name)==v for name,v in launch['snapshot'].items())
    episodes=OUT/'episodes'
    assert all((episodes/('episode-'+r['eid'])/'scored.json').is_file() for r in rows)
    labels={(v['eid'],v['state']):v for v in seal['labels']}
    source=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    with gzip.open(source,'rt') as f:
        tasks={str(t['episode_id']):t for t in json.load(f)['episodes']}
    walker=Walker(ROOT)
    pairs,conditions,arms,frames=[],[],[],[]
    for r in rows:
        e=r['eid']
        ep=tasks[e]
        h=r['h']+6
        folder='episode-'+e
        d=episodes/folder
        s=read(d/'scored.json')
        assert s['seal']==published['choices'] and s['utc']>=published['utc']
        assert (s['eid'],s['seed'],s['order'][-1])==(e,100,'native')
        assert len(s['order'])==len(set(s['order']))==len(s['hashes'])==13
        assert all(s['hashes'][name]==digest(d/(name+'.json')) for name in s['order'])
        native=read(d/'native.json')
        assert native['moves']==native['takeovers']==0
        assert (native['episode_id'],native['seed'],native['scene'])==(e,100,r['scene'])
        walker.replay(ep,text(native['actions']),native)
        base=dict(eid=e,seed=100,scene=r['scene'],src=r['src'],native=native['success'],
              native_spl=native['spl'],native_elapsed=native['elapsed'],native_steps=len(native['actions']),
              sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None,
              takeovers=1,moves=h-r['t'],total_moves=h-r['t'],handback=h,t=r['t'])
        rec=dict(base,retries=len(list(d.glob('failure-*.json'))))
        for j,st in enumerate(STATES):
            label=labels[e,st]
            active=label['chosen']
            assert s['order'][3*j]==st+'_'+active
            cond=dict(base,state=st,artificial_yaw=ANGLE[st],angle=label['angle'],
                      net_after_forward=label['angle'],sector=label['sector'],policy=active)
            lookup={}
            src=mid.PREVIOUS if st in dev.YAW else mid.OUT
            previous=src/'episodes'/folder
            journal=read(previous/'scored.json')
            assert (journal['eid'],journal['seed'])==(e,100)
            if st in mid.STATES:assert journal['choices']==seal['intermediate']
            for arm in ARMS:
                tag=st+'_'+arm
                q=read(d/(tag+'.json'))
                if arm==ARMS[0]:
                    face=q
                    if j==0:first=q
                validate(q,first,face,r,st,arm)
                assert (q['chosen'],q['angle'],q['sector'])==(active,cond['angle'],cond['sector'])
                frames+=verify_frames(q,r['h'],arm)
                f=previous/(tag+'.json')
                donor=read(f)
                assert (donor['episode_id'],donor['scene'],donor['seed'])==(e,r['scene'],100)
                assert donor['arm']==arm and donor['state']==st and tag in journal['order']
                assert donor['point']['xyz']==donor['xyz'][h]
                if st in dev.YAW:assert donor['success']==journal['success'][tag]
                else:assert digest(f)==journal['hashes'][tag]
                error,rot=compare_pose(q,donor,h)
                seq=r['actions']+suffix(r,st)+q['actions']
                assert h<len(seq)<=500
                xyz=walker.replay(ep,text(seq),q)
                assert abs(walker.geodesic(xyz[h])-r['goal_dist'])<.01
                scores=[project(z,ep['reference_path']) for z in xyz[h+1:h+17]]
                progress=int((q['success'] and len(q['actions'])<=16) or
                       any(d0<=1 and z-r['sh']>=1 for d0,z in scores))
                cond.update({arm+'_forward':int(q['actions'][0]==1),arm+'_progress16':progress,
                       'stream_'+arm:donor['success'],'stream_'+arm+'_spl':donor['spl']})
                rec.update({tag:q['success'],tag+'_spl':q['spl'],tag+'_steps':len(seq)})
                arms.append(dict(base,state=st,arm=arm,angle=q['angle'],success=q['success'],spl=q['spl'],
                     artificial_yaw=ANGLE[st],net_after_forward=q['angle'],
                     selected=int(active==arm),elapsed=q['elapsed'],since_takeover=q['since_takeover'],
                     first=''.join(v[0].upper() for v in q['initial']),forward=cond[arm+'_forward'],
                     progress16=progress,steps=len(seq),stop=int(seq[-1]==0),
                     max_position_error=error,quaternion_error=rot))
                lookup[arm]=q
            for name in LABELS:
                member=name if name in ARMS else label[name]
                cond.update({name:lookup[member]['success'],name+'_spl':lookup[member]['spl'],name+'_arm':member})
            cond['since_takeover']=lookup[active]['since_takeover']
            cond['elapsed']=lookup[active]['elapsed']
            conditions.append(cond)
        pairs.append(rec)
    assert (len(pairs),len(conditions),len(arms))==(63,252,756)
    result=dict(n=63,native=describe(pairs,'native'),endpoints=summarize(pairs,conditions,dev.YAW),
                intermediate=summarize(pairs,conditions,mid.STATES),
                max_pose_error=max(v['max_position_error'] for v in arms),
                budget_hits=sum(v['steps']==500 for v in arms),
                cap_without_stop=sum(v['steps']==500 and v['stop']==0 for v in arms),
                cost=dict(native_seconds=sum(r['native_elapsed'] for r in pairs),
                    total=sum(v['elapsed'] for v in arms),takeover=sum(v['since_takeover'] for v in arms),
                    moves=sum(v['moves'] for v in arms)))
    table(HERE/'paired.csv',pairs)
    table(HERE/'conditions.csv',conditions)
    table(HERE/'arms.csv',arms)
    table(HERE/'frames.csv',frames)
    dump(HERE/'summary.json',result)
    print('native',compact(result['native']),result['max_pose_error'])
    for name in ('endpoints','intermediate'):
        q=result[name]
        print(name,'interaction',q['interaction'])
        print(*(a+' '+compact(q['scores'][a]) for a in LABELS),q['holm'])


if __name__=='__main__':main()
