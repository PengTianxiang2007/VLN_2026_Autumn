"""Paired decoder interventions. Only read the earlier outcomes after all cells have completed."""
from collections import Counter
import csv
import importlib.util
import math
from statistics import mean, median
import sys

from first import (HERE,ROOT,OUT,LINK,IDS,ARMS,CELLS,YAW,HEADER,tasks,check,read,first_difference,
                   signature,digest,reference)
from paired import table,dump,describe,compact,compare

spec=importlib.util.spec_from_file_location('matched_statistics',HERE.parent/'run_20261226_04_crossed/report.py')
stats=importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)
TESTS=('C','R')


def decompose(writes,view,ctrl):
    """Y[M,B], M is recipient memory and B supplies the forced first output."""
    first=view+'_'
    tag=first+ctrl+'_'
    for end in ('','_spl'):
        def y(m,b):
            return writes[first+m+b+end]
        x,h=ctrl,'H'
        keep_x=y(h,x)-y(x,x)
        keep_h=y(h,h)-y(x,h)
        force_x=y(x,h)-y(x,x)
        force_h=y(h,h)-y(h,x)
        total=y(h,h)-y(x,x)
        keep=(keep_x+keep_h)/2
        force=(force_x+force_h)/2
        assert abs(keep+force-total)<1.e-8
        for name,v in dict(L=keep,B=force,T=total,L_X=keep_x,L_H=keep_h,B_X=force_x,B_H=force_h).items():
            writes[tag+name+end]=v


def paired(rows,control):
    factors=('L','B','T','L_X','L_H','B_X','B_H')
    out={q:stats.crossover(rows,'aligned_'+control+'_'+q,'side_'+control+'_'+q) for q in factors}
    for field in ('delta_sr','delta_spl'):
        assert abs(out['L'][field]+out['B'][field]-out['T'][field])<1.e-7
    for v in YAW:
        def arm(m,b):
            return v+'_'+m+b
        a=control
        out[v]=dict(H_vs_X=compare(rows,arm(a,a),arm('H','H')),
                    memory_at_X=compare(rows,arm(a,a),arm('H',a)),
                    memory_at_H=compare(rows,arm(a,'H'),arm('H','H')),
                    batch_at_X=compare(rows,arm(a,a),arm(a,'H')),
                    batch_at_H=compare(rows,arm('H',a),arm('H','H')),
                    effects={q:mean(r[v+'_'+control+'_'+q] for r in rows) for q in factors})
    return out


def compute_holm(pairs):
    for field in ('p_scene','p_episode'):
        prev=0.
        ordered=sorted((pairs[c]['L'][field],c) for c in TESTS)
        for i,(p,c) in enumerate(ordered):
            prev=max(prev,min(1.,(len(ordered)-i)*p))
            pairs[c]['L'][field+'_holm']=prev


def check_earlier(q,stage,e,view,arm):
    path=OUT.parent/LINK[stage]/'episodes'/('episode-'+e)/(view+'_'+ARMS[arm]+'.json')
    earlier=read(path)
    return {k:int(q[k]==earlier[k]) for k in ('point','initial','slots','hashes','actions','success','spl')}


def details(q,prior):
    block=q['first']
    seq=block['tokens']
    assert seq[:3]==HEADER and len(seq)==len(block['nll'])==len(block['greedy'])
    assert q['first']['images']==prior['first']['images']
    mismatch=first_difference(q,prior)
    p=math.exp(-block['nll'][mismatch]) if mismatch is not None else None
    limit=mismatch+1 if mismatch is not None else len(seq)
    greedy_ok=int(prior['first']['greedy'][:limit]==block['greedy'][:limit])
    assert len(seq)>len(HEADER)
    return dict(second_call=int(q['model_calls']>1),final_eos=int(seq[-1] in (151643,151645)),
         generated_tokens=' '.join(map(str,seq)),generated_nll=' '.join(map(str,block['nll'])),
         calls=q['model_calls'],proposal=''.join(a[0].upper() for a in q['initial']),
         executed=min(len(q['initial']),len(q['actions'])),
         unused=max(0,len(q['initial'])-len(q['actions'])),
         changed=int(mismatch is not None),changed_at=mismatch,probability=p,
         low=int(p is not None and p<.01),same_local_greedy=greedy_ok,
         raw_greedy_disagreements=sum(x!=y for x,y in zip(seq,block['greedy'])),
         mean_block_nll=mean(block['nll'][len(HEADER):]),n_tokens=len(seq),forced=int(block['forced']))


def collect(stage):
    original=HERE.parent/LINK[stage]
    with (original/'arms.csv').open() as f:
        native={}
        for z in csv.DictReader(f):
            entry=(int(float(z['native'])),float(z['native_spl']))
            assert native.setdefault(z['eid'],entry)==entry
    dest=OUT/stage
    launch=read(dest/'launch.json')
    assert launch['protocol']['seal']==signature()
    assert all(digest(ROOT/p)==sha for p,sha in launch['snapshot'].items())
    inputs=tasks(stage,execute=True)
    assert len(native)==len(inputs) and launch['protocol']['manifest']==IDS[stage]
    assert all((dest/'episodes'/('episode-'+m['eid'])/'scored.json').exists() for m in inputs)
    rows=[]
    arms=[]
    for r in inputs:
        e=r['eid']
        root=dest/'episodes'/('episode-'+e)
        s=read(root/'scored.json')
        assert (s['eid'],s['scene'],s['seed'])==(e,r['scene'],100)
        base=dict(eid=e,scene=r['scene'],src=r['src'],seed=100,t=r['t'],handback=r['h']+6,
                  native=native[e][0],native_spl=native[e][1],sol_full=None,sol_full_spl=None,
                  sol_full_seconds=None,sol_full_moves=None)
        row=dict(base,attempts=len(set(s['refs'].values())),failures=len(list(root.glob('failure-*.json'))))
        assert len(s['refs'])==14
        for view in YAW:
            group={}
            tokens={}
            for cell in CELLS:
                m,b=cell
                key=view+'_'+cell
                chosen=s['refs'][key]
                assert chosen==view+'_'+reference(cell,tokens)
                q=group[cell]=read(root/(chosen+'.json'))
                if m==b:
                    tokens[m]=q['first']['tokens']
                h=base['handback']
                assert (q['episode_id'],q['scene'],q['arm'],q['state'])==(e,base['scene'],ARMS[m],view)
                assert q['success']==s['success'][key] and q['handback']==h
                assert q['first']['forced']==(chosen[-1]!=chosen[-2])
                assert q['moves']==h-base['t'] and len(q['actions'])+h<=500
                if key=='aligned_CC':
                    ref=q
                assert all(q[k]==ref[k] for k in ('before','before_turns','hashes','slots'))
                assert q['xyz'][:h+1]==ref['xyz'][:h+1]
                check(q,group[m*2],group[b*2])
                metrics=details(q,group[m*2])
                match={}
                if m==b:
                    match={'earlier_'+k:v for k,v in check_earlier(q,stage,e,view,m).items()}
                unit=dict(base,arm=cell,state=view,ref=chosen,is_actual=int(chosen==key),takeovers=1,
                          moves=q['moves'],total_moves=q['moves'],steps=h+len(q['actions']),
                          success=q['success'],spl=q['spl'],since_takeover=q['since_takeover'],
                          elapsed=q['elapsed'],post=''.join('SFLR'[j] for j in q['actions']),
                          **metrics,**match)
                arms.append(unit)
                row[key]=q['success']
                row[key+'_spl']=q['spl']
            for x in TESTS:
                decompose(row,view,x)
        rows.append(row)
    assert len(rows)==len({r['eid'] for r in rows})==len(arms)//14
    return rows,arms


def summarize(rows,arms):
    out=dict(n=len(rows),native=describe(rows,'native'))
    out['scores']={q:describe(rows,q) for q in (v+'_'+cell for v in YAW for cell in CELLS)}
    data=out['comparisons']={ctrl:paired(rows,ctrl) for ctrl in TESTS}
    compute_holm(data)
    forced=[a for a in arms if a['changed']]
    replayed=[a for a in arms if a['is_actual']]
    naturally=[a for a in replayed if not a['forced']]
    checks={k:sum(1-a[k] for a in naturally) for k in naturally[0] if k.startswith('earlier_')}
    out['reproduction']=dict(n=len(naturally),different=checks,
        affected=sorted({a['eid'] for a in naturally if not all(a[k] for k in checks)}))
    out['cost']=dict(requested=len(arms),executed=len(replayed),forced=sum(a['forced'] for a in replayed),
           aliases=len(arms)-len(replayed),failures=sum(r['failures'] for r in rows),
           **{k:sum(a[k] for a in replayed) for k in ('elapsed','calls','since_takeover','steps','moves')})
    out['support']=dict(unit='logical_cell',changed=len(forced),low_probability=sum(a['low'] for a in forced),
        cross_greedy_checks=sum(a['same_local_greedy'] for a in forced),
        median_probability=median(a['probability'] for a in forced) if forced else None,
        unused=sum(a['unused'] for a in arms),originals_with_processor_changes=sum(
            int(a['raw_greedy_disagreements']>0) for a in naturally))
    real_forced=[r for r in replayed if r['changed']]
    assert all(a['forced']==a['changed'] for a in replayed)
    out['support_unique']=dict(unit='physical_trajectory',changed=len(real_forced),
        low_probability=sum(a['low'] for a in real_forced),
        cross_greedy_checks=sum(a['same_local_greedy'] for a in real_forced),
        median_probability=median(a['probability'] for a in real_forced) if real_forced else None,
        second_call=sum(a['second_call'] for a in replayed),unused=sum(a['unused'] for a in replayed),
        missing_eos=sum(1-a['final_eos'] for a in replayed))
    out['support_by_cell']={}
    for cell in CELLS[3:]:
        g=[a for a in forced if a['arm']==cell]
        out['support_by_cell'][cell]=dict(changed=len(g),low=sum(v['low'] for v in g),
                               median=median(v['probability'] for v in g) if g else None)
    return out


def main(stage):
    rows,arms=collect(stage)
    out={}
    for group in (['open','new'] if stage=='initial' else ['all','transfer','holdout']):
        subset=lambda xs:[r for r in xs if r['src']==group or group=='all']
        result=out[group]=summarize(subset(rows),subset(arms))
        print(group,compact(result['native']),result['reproduction'],result['support'])
        for x,v in result['comparisons'].items():
            print(x,*(f"{j}={v[j]['delta_sr']:.3f}" for j in ('L','B','T')),v['L']['p_scene_holm'])
    table(HERE/(stage+'_arms.csv'),arms)
    table(HERE/(stage+'_paired.csv'),rows)
    dump(HERE/(stage+'.json'),out)


if __name__=='__main__':
    main(sys.argv[1])
