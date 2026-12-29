"""What portion of the observed discordance occurs after identical first proposals?"""
from collections import Counter,defaultdict
import csv
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parent))
from paired import table,dump,read

STATES=('aligned','side')
PAIRS=[('history','original'),('repeat','original'),('history','repeat')]
GROUPS={'13_heading':82,'41_asena_heading':22,'43_interface_eval':63}
PARTS=['same_first','same_block','common4','common8','common16','common32','identical']


def text(seq):
    return ''.join('SFLR'[a] for a in seq)


def collect(label):
    src=HERE.parent/('run_20261226_'+label)
    out=ROOT/'outputs'/src.relative_to(ROOT/'experiments')
    assert (src/'summary.json').is_file()
    rg=defaultdict(dict)
    with (src/'arms.csv').open() as stream:
        for r in csv.DictReader(stream):
            e=r['eid']
            assert int(r['seed'])==100
            yaw=r.get('yaw',r.get('state'))
            key=(r.get('src','open'),e,yaw)
            tag=yaw+'_'+r['arm']
            folder=out/'episodes'/('episode-'+e)
            q=read(folder/(tag+'.json'))
            lock=read(folder/'scored.json')
            h=int(r['handback'])
            actions=text(q['actions'])
            plan=''.join(a[0].upper() for a in q['initial'])
            assert (q['episode_id'],q['scene'],q['arm'])==(e,r['scene'],r['arm'])
            assert lock['seed']==100 and lock['success'][tag]==q['success']==int(float(r['success']))
            assert abs(q['spl']-float(r['spl']))<1.e-6
            assert len(q['xyz'])==h+len(actions)+1==int(r['steps'])+1
            assert 0<len(plan) and 'S' not in actions[:-1]
            assert plan.startswith(actions) or actions.startswith(plan), (e,plan,actions[:8])
            assert r['arm'] not in rg[key]
            rg[key][r['arm']]=dict(row=r,q=q,plan=plan,actions=actions,h=h)
    assert len(rg)==2*GROUPS[label]
    result=[]
    for (part,e,st),arms in sorted(rg.items()):
        assert st in STATES and set(arms)=={'original','history','repeat'}
        for a,b in PAIRS:
            x,y=arms[a],arms[b]
            h=x['h']
            assert h==y['h'] and x['q']['point']==y['q']['point']
            u,v=x['actions'],y['actions']
            at=next((i for i,(xx,yy) in enumerate(zip(u,v)) if xx!=yy),min(len(u),len(v)))
            assert at<min(len(u),len(v)) or u==v
            assert x['q']['xyz'][:h+at+1]==y['q']['xyz'][:h+at+1]
            plan=x['plan']
            ok=(plan==y['plan'] and len(plan)<=at)
            xs,ys=x['q']['success'],y['q']['success']
            if u==v:
                assert xs==ys and abs(x['q']['spl']-y['q']['spl'])<1.e-7
            record=dict(source=label,part=part,eid=e,seed=100,scene=x['row']['scene'],yaw=st,
                    handback=h,arm=a,control=b,native=int(float(x['row']['native'])),native_spl=float(x['row']['native_spl']),
                    first_arm=plan,first_control=y['plan'],same_proposal=int(plan==y['plan']),
                    arm_steps=len(u),control_steps=len(v),arm_success=xs,control_success=ys,
                    arm_spl=x['q']['spl'],control_spl=y['q']['spl'],common=at,
                    next_arm=u[at:at+4],next_control=v[at:at+4],gap=xs-ys,
                    same_first=int(at>=1),same_block=int(ok),identical=int(u==v),
                    divergence_at=None if u==v else at+1,
                    post_release_at=h+at if u!=v else None,
                    retired_early=int(plan==y['plan'] and not ok),
                    **{'common'+str(n):int(at>=n) for n in (4,8,16,32)})
            assert not record['same_block'] or record['same_first']
            result.append(record)
    return result


def count(rows):
    return dict(n=len(rows),different_actions=sum(1-r['identical'] for r in rows),
                flips=sum(abs(r['gap']) for r in rows),plus=sum(r['gap']==1 for r in rows),
                minus=sum(r['gap']==-1 for r in rows),net=sum(r['gap'] for r in rows))


def detailed(rows):
    all_rows=count(rows)
    fractions={}
    for part in PARTS:
        item=fractions[part]=count([r for r in rows if r[part]])
        item['share_of_flips']=item['flips']/all_rows['flips'] if all_rows['flips'] else None
    return dict(all_rows,**fractions,short_same_plan=sum(r['retired_early'] for r in rows))


def summary(rows):
    out={}
    for (a,b) in PAIRS:
        rr=[r for r in rows if r['arm']==a and r['control']==b]
        by_state={q:[r for r in rr if r['yaw']==q] for q in STATES}
        qty=len(by_state['aligned'])
        assert qty==len(by_state['side'])==len({r['eid'] for r in rr})
        def diff(test):
            x,y=(sum(v['gap'] for v in by_state[q] if test(v)) for q in STATES)
            return x-y
        both=detailed(rr)
        first=diff(lambda v:v['same_block'])
        later=diff(lambda v:not v['same_block'])
        assert diff(lambda _:True)==first+later
        examples=[r for r in rr if r['same_block'] and r['gap']]
        cases=sorted(examples,key=lambda r:(-r['common'],int(r['eid']),r['yaw']))
        out[a+'_minus_'+b]=dict(orientations={st:detailed(rs) for st,rs in by_state.items()},
            combined=both,interaction=dict(routes=qty,same_batch_numerator=first,other_numerator=later,
                                          total_numerator=first+later,delta=(first+later)/qty),
            examples=[{k:r[k] for k in ('eid','yaw','first_arm','common','next_arm','next_control','gap',
                           'arm_steps','control_steps')} for r in cases[:5]])
    return out


def main(section):
    assert section in ('initial','followup')
    all_rows=[]
    groups={}
    for name in GROUPS:
        if (name.startswith('43_'))!=(section=='followup'):
            continue
        rr=collect(name)
        all_rows.extend(rr)
        parts=['all'] if name.startswith('43_') else sorted(set(r['part'] for r in rr))
        for part in parts:
            sample=[r for r in rr if part=='all' or r['part']==part]
            label=name+'_'+part
            groups[label]=summary(sample)
            for k,rec in groups[label].items():
                c=rec['combined']
                print(label,k,'flips',c['flips'],'of',c['n'],'same first',c['same_first']['flips'],
                      'same block',c['same_block']['flips'],'in',c['same_block']['n'],
                      'at least 8,16,32',*[c['common'+str(j)]['flips'] for j in (8,16,32)],
                      'interaction',rec['interaction']['total_numerator'])
    table(HERE/(section+'_pairs.csv'),all_rows)
    dump(HERE/(section+'.json'),groups)


if __name__=='__main__':main(sys.argv[1])
