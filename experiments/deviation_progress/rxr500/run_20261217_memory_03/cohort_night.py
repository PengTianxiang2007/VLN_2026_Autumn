"""Input-only manifests. Outcome metadata is deliberately separate."""
import hashlib,json,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs/deviation_progress/rxr500'/HERE.name
sys.path.insert(0,str(HERE.with_name('run_20261217_memory_02')))
from trials import cases,sources,simple,structured
sources.DATA['F']=OUT.with_name('run_20261217_spatial_02')

SPLIT={
    'dev': [('open',0,20), ('E',0,10)],
    'screen': [('open',20,30), ('E',10,30)],
    'larger': [('open',50,50), ('E',40,110)],
    'heldD':[('D',0,150)],
    'heldF':[('F',0,150)]
}

def panel(name):
    if name=='mini':
        return jobs('dev')[:10]+jobs('dev')[40:50]
    return jobs(name)

def jobs(name):
    return [t for group,start,count in SPLIT[name] for t in cases(group,start,count)]

def summary(tasks):
    return [(g,k,len(list(simple.checkpoints(c['actions']))),hashlib.sha256(
        json.dumps([c['instruction'],c['actions'],c['capture']]).encode()).hexdigest()) for g,k,c in tasks]

if __name__=='__main__':
    previous=set()
    keys=set()
    for name in SPLIT:
        tasks=panel(name)
        assert len(tasks)==2*sum(n for _,_,n in SPLIT[name])
        ids={(g,k) for g,k,c in tasks}
        assert not ids&keys
        keys.update(ids)
        texts={' '.join(c['instruction'].strip().casefold().split()) for _,_,c in tasks}
        assert all(a[2]['instruction']==b[2]['instruction'] for a,b in zip(tasks[::2],tasks[1::2]))
        x=summary(tasks)
        print(name,len(x),len(texts),'repeated instructions',len(texts&previous),'checks',sum(r[2] for r in x),'max',max(r[2] for r in x))
        previous.update(texts)
        dest=HERE/(name+'_tasks.json')
        if dest.exists():assert json.loads(dest.read_text())==[list(r) for r in x]
        else:dest.write_text(json.dumps(x,indent=1))
