"""Post-lock analysis of the language-only policy. Never imported by a learner."""
from collections import Counter
import csv
import importlib.util
import json
import math
from pathlib import Path
from statistics import mean
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
def folder(i):
    path,=BASE.glob(f'run_20261226_{i}_*')
    return path

spec=importlib.util.spec_from_file_location('suffix_trial',HERE/'run.py')
trial=importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)
ROOT,OUT=trial.ROOT,trial.OUT
read,hash_json,digest,checkpoint=trial.read,trial.hash_json,trial.digest,trial.checkpoint
sys.path[:0]=[str(BASE),str(folder('20')),str(folder('05'))]
from paired import compare,describe,compact,table,dump,project
from core.evo_turnback.language import readout,choose,empty,update,select
from core.evo_bridge.memory import WORD
from core.evo_handoff.stream import sample_before

R2=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
DEV=OUT.parent/folder('04').name
PHYS=('native','selected','full','cut','fixed','warm_full','warm_cut','warm_selected')


def holm(p):
    value=0
    result={}
    for j,k in enumerate(sorted(p,key=p.get)):
        value=max(value,min(1.,(len(p)-j)*p[k]))
        result[k]=value
    return result


def csvrows(p):
    with p.open() as f:return list(csv.DictReader(f))


def task_groups(rows,arms):
    d=dict(n=len(rows))
    if not rows:return d
    d['readouts']=Counter(r.get('group') or 'same' for r in rows)
    d['chosen']=Counter(r.get('choice','native') for r in rows)
    d['committed']=sum(r.get('committed',0) for r in rows)
    d['restarts']=sum(r.get('takeovers',0) for r in rows)
    d['seconds']=sum(r.get('experiment_seconds',0) for r in rows)
    d['motion']=sum(r.get('moves',0) for r in rows)
    for k in arms:d[k]=describe(rows,k)
    d['paired']={k:compare(rows,k,'selected',ci=k in ('native','full','fixed')) for k in arms if k!='selected'}
    if 'full' in arms:
        d['holm']={a:holm({x:d['paired'][x][a] for x in ('full','fixed')}) for a in ('p_episode','p_scene')}
        d['always_cut_vs_full']=compare(rows,'full','cut')
    if 'warm_full' in arms:
        d['always_warm_vs_cold']=compare(rows,'full','warm_full')
        d['word_effect_in_warm']=compare(rows,'warm_full','warm_cut')
        d['warm_interaction']=mean(r['warm_cut']-r['warm_full']-r['cut']+r['full'] for r in rows)
    if any('gold' in r for r in rows):
        labels=[r for r in rows if r.get('gold') is not None]
        d['known']=dict(n=len(labels),exact=sum(r['exact'] for r in labels),inside=sum(r['inside'] for r in labels))
    if all(k+'_32' in r for r in rows for k in arms if k!='native'):
        d['next32']={k:sum(r[k+'_32'] for r in rows) for k in arms if k!='native'}
    return d


def frozen():
    assert checkpoint(2).is_file()
    dev=trial.data('dev',trial.DEV_SHA)
    counts=empty()
    for i,items in enumerate((dev[:55],dev[55:])):
        assert read(checkpoint(i))==counts
        counts=update(counts,trial.ballots(items,counts))
        assert read(OUT/'dev'/f'update{i+1}.json')['after']==hash_json(counts)
    assert read(checkpoint(2))==counts
    return counts


def declared(r,counts):
    f=trial.path(r)
    s=read(f/'scored.json')
    d=read(f/'commit.json')
    assert digest(f/'commit.json')==s['commit_sha'] and s['seed']==100
    assert d['eid']==s['eid']==r['eid'] and d['policy']==s['policy']==hash_json(counts)
    assert d['frames']==sorted(set(d['frames'])) and d['frames'][-1]==r['h'] and len(d['frames'])<=16
    a=d['answer']
    assert a['t']==r['h'] and (a['valid'] or not a['sub'])
    v=readout(r['original'],a['sub'])
    assert v==d['readout'] and v['word']==a['word']
    assert s['choice']==d['choice']==select(counts,v['group'],r['block'],r['rank'])==list(s['trials'])[0]
    trials={}
    for key,x in s['trials'].items():
        assert x==read(f/(key+'.json')) and x['commit_sha']==s['commit_sha']
        assert x['start_ns']>d['timestamp_ns'] and x['actions'].startswith(''.join('SFLR'[q] for q in r['actions']))
        assert x['moves']==r['h']-r['t'] and x['scene']==r['scene'] and x['episode_id']==r['eid']
        assert x['frames']==(sample_before(r['h']) if key.startswith('warm') else [])+[r['h']]
        trials[key]=x
    for alias,target in s['aliases'].items():
        assert not v['group'] and alias=='cut' and target=='full' or (not v['group'] and alias=='warm_cut' and target=='warm_full')
        trials[alias]=trials[target]
    if r['block']=='eval':
        assert set(trials)==set(trial.ARMS) and len(s['trials'])==(4 if v['group'] else 2)
    else:assert len(trials)==1
    local={k:v[k] for k in ('group','word','words')}
    local.update(valid=int(a['valid']),alarm=int(a['alarm']),reader_compute=a['seconds'],reader_seconds=d['reader_seconds'],
       eid=r['eid'],scene=r['scene'],seed=100,stage=s['block'],t=r['t'],h=r['h'],takeovers=1,moves=r['h']-r['t'],
       choice=s['choice'],committed=len(s['trials']),since_takeover=trials[s['choice']]['since_takeover'],
       experiment_seconds=s['experiment_seconds'],retries=len(list(f.glob('failure-*.json'))),
       sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
    return local,trials,a


def add(row,k,s):
    row[k]=s['success']
    row[k+'_spl']=s['spl']


def development():
    bank=frozen()
    meta={q['eid']:q for q in csvrows(HERE/'dev.csv')}
    anchors={q['eid']:q for q in read(DEV/'anchors.json')}
    rows=[]
    for r in trial.data('dev',trial.DEV_SHA):
        counts=read(checkpoint(0 if r['block']=='first' else 1))
        row,v,a=declared(r,counts)
        add(row,'selected',v[row['choice']])
        e=r['eid']
        p=meta[e]['position']
        point=anchors[e]['points'][p]
        assert r['actions']==point['actions']
        ref=len(WORD.findall(r['original']))-len(WORD.findall(point['text']))
        row.update(position=p,reference_word=ref,exact_word=int(row['word']==ref),rank=r['rank'])
        native=(R2/f'episode-{e}/result.json' if anchors[e]['src']=='open' else DEV/f'episodes/episode-{e}/native.json')
        b=read(native)
        assert b['episode_id']==e and b['seed']==100 and b['instruction']==r['original']
        add(row,'native',b)
        rows.append(row)
    out=dict(counts=bank,choices={g:choose(bank,g) for g in ('small','large','pooled')})
    for key in ('all','first','second','early','late'):
        rr=[r for r in rows if key in ('all',r['stage'],r['position'])]
        v=task_groups(rr,('native','selected'))
        v.update(exact_word=sum(q['exact_word'] for q in rr),valid=sum(q['valid'] for q in rr))
        out[key]=v
        print(key,compact(v['native']),compact(v['selected']),v['readouts'],v['exact_word'])
    table(HERE/'training.csv',rows)
    dump(HERE/'training.json',out)
    print('frozen',out['choices'])


def evaluate():
    bank=frozen()
    loaded=read(OUT/'eval/launch.json')
    assert loaded['protocol']['policy']==hash_json(bank)
    info=trial.data('eval',loaded['protocol']['sha'])
    assert all((trial.path(r)/'scored.json').exists() for r in info),'Do not open partial tests'
    cases={r['eid']:r for r in info}
    from progress import align,check,source,target,score,Walker
    db,fg=source()
    w=Walker(ROOT)
    rows=[]
    for item in csvrows(HERE/'eval.csv'):
        e=item['eid']
        origin=ROOT/item['source']
        assert digest(origin)==item['sha']
        source_entry=read(origin)
        b=source_entry['outcomes']['A']
        assert source_entry['seed']==100 and b['episode_id']==e and b['scene']==item['scene']
        row=dict(eid=e,seed=100,scene=b['scene'],component=item['group'],status=item['status'],
              takeovers=0,moves=0,committed=0,eligible=0,sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        add(row,'native',b)
        if e not in cases:
            assert item['status']!='ready'
            for k in PHYS[1:]:add(row,k,b)
            rows.append(row)
            continue
        r=cases[e]
        local,trials,ans=declared(r,bank)
        assert item['status']=='ready' and row['scene']==local['scene']
        row.update(local,eligible=int(r['goal_dist']>=3.),goal_h=r['goal_dist'],dh=float(item['dh']))
        selected=row['choice']
        fixed=choose(bank,'pooled') if row['group'] else 'full'
        x=dict(trials,selected=trials[selected],fixed=trials[fixed],warm_selected=trials['warm_'+selected])
        poses={a:w.replay(db[e],v['actions'],v) for a,v in trials.items() if a==v['arm']}
        h=r['h']
        pos=poses['full'][h]
        assert math.dist(pos,r['xyz'])<.002
        assert all(all(math.dist(a,b)<1e-5 for a,b in zip(poses['full'][:h+1],z[:h+1])) for z in poses.values())
        label,spans=align(db[e],fg)
        q=check(ans,pos,db[e],spans)
        row.update({name:q[name] for name in ('chunk','gold','gold_word','inside','exact')})
        mark=target(db[e],fg,pos,None) if row['eligible'] else dict(status='near')
        row.update(milestone=mark['status'],fixed_choice=fixed)
        for k,v in x.items():
            score(row,db[e],h,mark,k,dict(v,xyz=poses[v['arm']],actions=v['actions'][h:]))
            row[k+'_seconds']=v['seconds']
        rows.append(row)
    assert len({r['eid'] for r in rows})==len(rows)==200
    primary=[q for q in rows if q['eligible']]
    out={}
    for key,items in [('all',rows),('returned',[r for r in rows if r['takeovers']]),('primary',primary),
        ('editable',[r for r in primary if r['group']]),('small',[r for r in primary if r['group']=='small']),
        ('large',[r for r in primary if r['group']=='large']),('milestone',[r for r in primary if 'selected_32' in r]),
        ('transfer',[r for r in rows if r['component']=='transfer']),('holdout',[r for r in rows if r['component']=='holdout'])]:
        v=task_groups(items,PHYS)
        out[key]=v
        if items:print(key,*(k+' '+compact(v[k]) for k in ('native','full','cut','selected','warm_selected')),v['readouts'])
    table(HERE/'evaluation.csv',rows)
    dump(HERE/'evaluation.json',out)


def alerts():
    bank=frozen()
    directory=OUT.parent/folder('17').name
    assert (folder('17')/'summary.json').is_file() and (folder('18')/'summary.json').is_file()
    assert all((OUT.parent/folder('18').name/i/'published.json').is_file() for i in ('terminal','local'))
    rows=[]
    for entry in csvrows(folder('17')/'partition.csv'):
        block,e=entry['stage'],entry['eid']
        if block not in ('open','transfer','holdout'):continue
        v=read(directory/block/('episode-'+e)/'scored.json')
        assert v['seed']==100 and v['eid']==e
        arms=v['outcomes']
        b=arms['A']
        row=dict(eid=e,seed=100,scene=b['scene'],component=block,takeovers=int(v['context'] is not None),
                 moves=0,sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        add(row,'native',b)
        if v['context']:
            z=readout(v['instruction'],v['checks'][-1]['sub'])
            assert z['word']==v['word'] and z['suffix']==v['command']
            assert (z['group'] is not None)==('D' in arms)
            text={'cut':'C','full':'D' if 'D' in arms else 'C'}
            op=choose(bank,z['group'])
            fixed=choose(bank,'pooled') if z['group'] else 'full'
            row.update(group=z['group'],word=z['word'],choice=op,arm=text[op],fixed_choice=fixed,
                 elapsed=arms[text[op]]['elapsed'],t=v['steps'])
            for k,a in dict(text,selected=text[op],fixed=text[fixed]).items():add(row,k,arms[a])
        else:
            for k in ('cut','full','selected','fixed'):add(row,k,b)
        rows.append(row)
    assert len(rows)==len({r['eid'] for r in rows})==300
    out={}
    for g in ('open','transfer','holdout','combined'):
        rs=[r for r in rows if r['component']==g or (g=='combined' and r['component']!='open')]
        v=task_groups(rs,('native','full','cut','fixed','selected'))
        out[g]=v
        print(g,compact(v['native']),compact(v['full']),compact(v['cut']),compact(v['selected']))
    table(HERE/'alerts.csv',rows)
    dump(HERE/'alerts.json',out)


if __name__=='__main__':{'dev':development,'eval':evaluate,'alerts':alerts}[sys.argv[1]]()
