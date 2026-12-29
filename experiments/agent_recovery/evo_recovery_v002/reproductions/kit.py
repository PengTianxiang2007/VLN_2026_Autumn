"""Publish a small, local, CPU-only reproducibility archive with no image or text inputs."""
import argparse
from pathlib import Path
import hashlib
import json
import shutil
import tempfile
import subprocess
import sys
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import csv

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
sys.path[:0]=[str(HERE),str(ROOT),str(BASE)]
from paired import read,dump
from verify_interface import make
from core.evo_handback import decide,load_state
from core.evo_turnback import arc
from core.evo_reconsider import policy
from core import evo_abstain
from export_state import RELEASES,policy as digest

OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
PROJECT=ROOT.parents[2]/'EvoRecoveryNav'
BUNDLE='EvoRecoveryNav_replay'
CORE=('evo_handback.py','evo_handback_training.py','evo_boundary.py','evo_abstain.py','evo_recovery/__init__.py','evo_recovery/experts.py',
      'evo_turnback/__init__.py','evo_turnback/arc.py','evo_turnback/revisit.py','evo_turnback/choice.py',
      'evo_handoff/__init__.py','evo_handoff/stream.py','evo_reconsider/__init__.py','evo_reconsider/policy.py')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def source(n):
    p,=BASE.glob(f'run_*_{n}_*')
    return p


def csv_rows(p):
    with p.open() as f:return list(csv.DictReader(f))


def write(file,data):
    file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')


def copy(p,to):
    assert p.is_file() and not p.is_symlink()
    to.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(p,to)


def events(name,d,k):
    items=[]
    if name=='interface':
        records={q['eid']:q for q in read(d/'positions.json')}
        ledger=read(d/f'choices-{k}.json')
        for label in ledger['labels']:
            e=label['eid']
            q=make(records[e],label['state'])
            st,a,y=read(d/f'block{k}'/('episode-'+e)/'feedback.json')
            assert (st,a)==(label['sector'],label['arm'])
            items.append(dict(q,context=st,arm=a,bit=y))
    else:
        # The published report has already verified every empty feedback record.
        # Skip those files on shared storage. The immutable signal digest checks order.
        key='physical' if name=='angle' else 'feasible'
        chosen={v['eid'] for v in csv_rows(BASE/d.name/'paired.csv') if int(v[key])}
        all_ids=read(d/'launch.json')['protocol']['groups'][k]
        assert len(all_ids)==384
        ids=[e for e in all_ids if e in chosen]
        for e in ids:
            file='actions_only.json' if name=='angle' else 'terminal.json'
            value=read(d/f'round{k}'/('episode-'+e)/file)
            assert value is not None
            assert set(value)==({'correction','after'} if name=='angle' else {'choice','context','success'})
            items.append(value)
    return items


def state_chain(target,name):
    dirname,file=RELEASES[name]
    src=OUT/dirname
    assert (BASE/dirname/'summary.json').is_file(),'Await full training report'
    bundle=target/HERE.relative_to(ROOT)
    for fp in (HERE/file,(HERE/file).with_suffix('.source.json')):copy(fp,bundle/fp.name)
    info=read((HERE/file).with_suffix('.source.json'))
    records=[]
    for k,x in enumerate(info['chain']):
        group=events(name,src,k)
        records.append(dict(before=x['input'],after=x['output'],signal=x['signal'],events=group))
    write(target/'records'/(name+'.json'),records)


def abstention(target):
    path=source(57)
    stats=read(path/'G4.json')
    seen=csv_rows(path/'observed.csv')
    data=[]
    state=evo_abstain.empty()
    for k,block in enumerate(stats['generations']):
        signals=[[r['cell'],r['choice'],int(r['executed_success'])] for r in seen if int(r['block'])==k]
        new=evo_abstain.update(state,signals)
        assert new==block['bank']
        data.append(dict(events=signals,before=digest(state),signal=digest(signals),after=digest(new)))
        state=new
    write(target/'records/abstain.json',data)
    write(target/'records/abstain_G4.json',state)


def stop_check(target):
    s=source(51)
    data=csv_rows(s/'train_results.csv')
    history=OUT/s.name/'train'
    assert len(data)==380
    records=[]
    for k in range(4):
        x=read(history/f'update{k+1}.json')
        events=[dict(context=r['context'],choice=r['choice'],success=int(r['live']))
                for r in data if int(r['block'])==k and int(r['disagree'])]
        assert digest(events)==x['signal']
        records.append(dict(before=x['before'],after=x['after'],signal=x['signal'],events=events))
    copy(s/'policy.py',target/'stop_check.py')
    write(target/'records/stop.json',records)
    copy(history/'G4.json',target/'records/stop_G4.json')


def boundary(target):
    s=source(60)
    assert (s/'decisions.json').is_file()
    data=csv_rows(s/'paired.csv')
    assert len(data)==234
    blocks=[]
    for k in range(4):
        info=read(OUT/s.name/f'update{k+1}.json')
        rows=[q for q in data if int(q['stage'])==k]
        obs=[[int(q['angle']),q['arm'],int(q['p6']),int(q['chosen'])] for q in rows]
        assert len(obs)==info['n'] and digest(obs)==info['feedback']
        blocks.append(dict(before=info['previous'],after=info['policy'],signal=info['feedback'],events=obs,
                           tickets=[int(q['ticket']) for q in rows]))
    write(target/'records/boundary.json',blocks)
    copy(OUT/s.name/'G4.json',target/'records/boundary_G4.json')
    points=[]
    for n in range(52,56):
        for q in csv_rows(s/f'transfer{n}.csv'):
            points.append([q['group'],q['eid'],q['state'],int(q['angle']) if q['angle'] else None])
    write(target/'records/angles.json',points)


def test_points(bank):
    result=[]
    for n,part in ((43,''),(52,'r2r'),(52,'rxr')):
        assert (source(n)/'summary.json').is_file()
        src=OUT/source(n).name/part
        records={q['eid']:q for q in read(src/'positions.json')}
        labels=read(src/'choices.json')
        if n==43:labels=labels['committed']
        assert len(labels)==len(records)*2
        for q in labels:
            e=q['eid']
            opt=make(records[e],q['state'])
            answer=decide(bank,**opt)
            assert (answer.arm,answer.angle)==(q['chosen'],q['angle'])
            group='/'.join(x for x in (str(n),part,'choice') if x)
            result.append(dict(opt,group=group,eid=e,state=q['state'],arm=q['chosen'],angle=q['angle'],
                               slots=list(answer.slots)))
    n=55
    assert (source(n)/'summary.json').is_file()
    for q in csv_rows(source(n)/'paired.csv'):
        if not int(q['physical']):continue
        opt=dict(correction=q['plan'],frame=int(q['h']),cutoff=int(q['h']))
        answer=decide(bank,**opt)
        assert answer.arm==q['choice'] and answer.angle==int(q['net_after_forward'])
        result.append(dict(opt,group='55/'+q['block'],eid=q['eid'],state='',arm=q['choice'],angle=answer.angle,
                           slots=list(answer.slots)))
    return result


def assemble(target,methods):
    for name in CORE:copy(ROOT/'core'/name,target/'core'/name)
    for name in ('core','scripts'):(target/name).mkdir(exist_ok=True)
    (target/'core/__init__.py').write_text('')
    copy(ROOT/'scripts/evo_handback_example.py',target/'scripts/evo_handback_example.py')
    copy(HERE/'replay_cpu.py',target/'replay.py')
    copy(HERE/'KIT.md',target/'README.md')
    for name in ('SHA256SUMS','spec.json','verify.py','sources.csv','scores.csv','effects.csv','cases.csv'):
        copy(PROJECT/'audit'/name,target/'audit'/name)
    for name in methods:
        if name=='abstain':abstention(target)
        elif name=='stop':stop_check(target)
        elif name=='boundary':boundary(target)
        else:state_chain(target,name)
    write(target/'records/index.json',dict(methods=methods))
    if 'interface' in methods:
        write(target/'records/decisions.json',test_points(load_state()))
        # Ship only the predefined order and the two-arm counter. No posteriors or labels.
        p=source(59)
        assert (p/'summary.json').is_file()
        order=read(p/'design.json')['order']
        write(target/'records/order.json',{k:[q['ids'] for q in blocks] for k,blocks in order.items()})
        copy(p/'sequential.py',target/'sequential.py')
    files=sorted(p for p in target.rglob('*') if p.is_file())
    (target/'SHA256SUMS').write_text(''.join(sha(p)+'  '+str(p.relative_to(target))+'\n' for p in files))


def build(release):
    methods=['angle'] if not release else ['angle','interface','release','abstain','stop','boundary']
    dest=(PROJECT if release else OUT/'reproductions')/(BUNDLE+'.zip')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir='/tmp',prefix='replay-kit-') as tmp:
        root=Path(tmp)/BUNDLE
        assemble(root,methods)
        out=Path(tmp)/dest.name
        with ZipFile(out,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
            for f in sorted(p for p in root.rglob('*') if p.is_file()):
                name=str(f.relative_to(tmp))
                assert f.suffix in ('','.py','.md','.csv','.json') and f.stat().st_size<60_000_000
                d=ZipInfo(name,(2026,12,27,0,0,0))
                d.compress_type=ZIP_DEFLATED
                d.external_attr=0o100644<<16
                z.writestr(d,f.read_bytes())
        copydir=Path(tmp)/'unpack'
        with ZipFile(out) as z:
            assert z.testzip() is None
            z.extractall(copydir)
        target=copydir/BUNDLE
        for cmd in (['replay.py'],['audit/verify.py']):
            subprocess.run([sys.executable,'-IBS',*cmd],cwd=target,check=True)
        if release:
            subprocess.run([sys.executable,'-IBS','scripts/evo_handback_example.py'],cwd=target,check=True)
        part=dest.with_suffix('.part')
        shutil.copyfile(out,part)
        assert sha(part)==sha(out)
        part.replace(dest)
        print(dest,dest.stat().st_size,sha(dest))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--final',action='store_true')
    build(p.parse_args().final)
