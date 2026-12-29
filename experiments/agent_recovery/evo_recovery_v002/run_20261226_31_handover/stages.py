"""Only the executed prefix and first non-turn proposal are needed for the intervention."""
from collections import Counter
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUTPUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
OUT=OUTPUT/HERE.name
OLD=BASE/'run_20261226_12_resume'
FACE=BASE/'run_20261226_22_facing'
sys.path[:0]=[str(ROOT),str(BASE),str(OLD),str(FACE)]
from run import groups,path,STAGES
from prefixes import causal
from paired import read
from core.evo_turnback.orient import leading
from scripts.evo_workers import digest,save


def origin(stage,e):
    return OUTPUT/FACE.name/stage/'episodes'/('episode-'+e)


def scheduled(stage):
    assert stage in ('dev','eval')
    data=[(k,e) for k,b in enumerate(groups()) for e in b if (k<2)==(stage=='dev')]
    assert len(data)==(97 if stage=='dev' else 200)
    assert all((path(k,e)/'scored.json').exists() for k,e in data)
    assert (FACE/(stage+'.json')).exists()
    return data


def stop(seq,left):
    turns=leading(iter(seq),left)
    return dict(turn=turns,edge='limit' if len(turns)>=min(left-1,12) else seq[len(turns)])


def case(stage,k,e):
    s=read(path(k,e)/'scored.json')
    assert (s['eid'],s['block'],s['seed'])==(e,STAGES[k],100)
    if not s['context']:return None
    t=s['steps']
    p=s['prefix_actions']
    r=causal(s)
    correction=r['correction'] if r else ''
    u=t+len(correction)
    b=r['b'] if r else t
    assert len(p)==t and (0<b<t if r else b==t)
    d=s['outcomes']['D']
    assert d['actions'].startswith(p) and d['handback']==t
    turn=stop(d['actions'][t:],500-t)
    shift=None
    fingerprint=None
    if r:
        root=origin(stage,e)
        assert (root/'scored.json').is_file()
        v=read(root/'B.json')
        assert v['actions'].startswith(p+correction) and v['handback']==u
        shift=stop(v['actions'][u:],500-u)
        fingerprint=v['point']['prefix']
    plans=[]
    if r and shift['turn']:plans.append('R')
    if b and turn['turn']:plans.append('T')
    if b:plans.append('W')
    return dict(eid=e,block=s['block'],instruction=s['instruction'],t=t,b=b,u=u,before=p,
        prefix=s['prefix'],approach=fingerprint,back=correction,alarm_turn=turn,arrival_turn=shift,plans=plans)


def main():
    stage=sys.argv[1]
    rows=[r for k,e in scheduled(stage) for r in [case(stage,k,e)] if r]
    dest=OUT/stage
    dest.mkdir(exist_ok=True,parents=True)
    f=dest/'cases.json'
    if f.exists():assert read(f)==rows
    else:save(f,rows)
    print(stage,len(rows),Counter(a for row in rows for a in row['plans']),digest(f))


if __name__=='__main__':main()
