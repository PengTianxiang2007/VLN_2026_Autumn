"""Build a local, deterministic source increment. The trained backbones stay in the workspace."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
DELIVERY=ROOT.parents[2]/'EvoRecoveryNav'
PROJECT='VLN_2026_Autumn'
PREFIX='EvoRecoveryNav_source'
EXTERNAL='experiments/deviation_progress/opennav100/run_20261215_moon_mia_01/'
CONTROLLERS=('evo_bridge','evo_continuation','evo_handoff','evo_reconsider','evo_resume','evo_turnback')
ENTRY=('evo_expiry','evo_abstain','evo_handback','evo_handback_training','evo_recovery_nav','evo_boundary')
SCRIPTS=('evo_episodes','evo_handback_example','evo_mia','evo_moon','evo_native','evo_reconsider',
         'evo_recovery_nav','evo_replay','evo_train_env','evo_workers')


def files():
    for name in CONTROLLERS:yield from (ROOT/'core'/name).glob('*.py')
    for name in ENTRY:yield ROOT/'core'/(name+'.py')
    for name in SCRIPTS:yield ROOT/'scripts'/(name+'.py')
    yield ROOT/'scripts/evo_recovery_nav.sh'
    for p in (ROOT/'tests').glob('test_evo*.py'):
        if p.name!='test_evo_recovery.py':yield p
    for p in BASE.rglob('*'):
        if p.suffix in {'.py','.sh'} and '__pycache__' not in p.parts:yield p
    for p in HERE.glob('*G4*.json'):yield p
    yield HERE/'native_r2.json'
    yield HERE/'README.md'
    yield BASE/'casebook/replay.template.html'
    yield BASE/'rxr_metrics/endpoints.csv'


def serialize(rows):
    f=StringIO()
    w=csv.DictWriter(f,fieldnames=['path','sha256','bytes'],lineterminator='\n')
    w.writeheader()
    w.writerows(sorted(rows,key=lambda r:r['path']))
    return f.getvalue().encode('utf-8')


def info(p,data):
    return dict(path=str(p),sha256=sha256(data).hexdigest(),bytes=len(data))


def prerequisites():
    # Use the exact active implementation of the pre-existing project, not just its Git ID.
    d,=OUT.glob('run_*_36_*')
    snap=json.loads((d/'r2r/launch.json').read_bytes())['snapshot']
    rows=[]
    for k,h in snap.items():
        if not (k.startswith(('core/evo_recovery/',EXTERNAL,'backbone/streamvln/'))
                or k in ('scripts/evaluate.py','core/rxr_handoff.py','core/paths.py')):continue
        r=info(k,(ROOT/k).read_bytes())
        assert r['sha256']==h,k
        rows.append(r)
    assert len(rows)>20
    return serialize(rows)


def package():
    data={'README.md':(HERE/'OVERLAY.md').read_bytes(),
          'check.py':(HERE/'overlay_check.py').read_bytes(),
          'prerequisites.csv':prerequisites()}
    for p in files():
        assert p.is_file() and not p.is_symlink(),p
        rel=str(Path(PROJECT)/p.relative_to(ROOT))
        assert rel not in data
        buf=p.read_bytes()
        if re.search(rb'-----BEGIN [A-Z ]*PRIVATE KEY-----|[s]k-[A-Za-z0-9_-]{32,}|[h]f_[A-Za-z0-9]{25,}',buf):
            raise ValueError('Forbidden credential-like material in '+rel)
        if p.name=='native_r2.json':
            assert all(re.fullmatch('[a-f0-9]{64}',r['instruction']) for r in json.loads(buf)['episodes'].values())
        data[rel]=buf
    for k in ['G4','release_G4','interface_G4']:
        v=str(Path(PROJECT)/HERE.relative_to(ROOT)/(k+'.json'))
        ref=json.loads(data[v[:-5]+'.source.json'])
        assert sha256(data[v]).hexdigest()==ref['sha256']
    data['manifest.csv']=serialize([info(k,v) for k,v in data.items()])
    return data


def stage(path):
    data=package()
    with ZipFile(path,'w') as z:
        for rel,buf in sorted(data.items()):
            row=ZipInfo(PREFIX+'/'+rel,(2026,12,27,0,0,0))
            row.create_system=3
            row.compress_type=ZIP_DEFLATED
            row.external_attr=(0o100755 if rel.endswith('.sh') else 0o100644)<<16
            z.writestr(row,buf,compresslevel=7)
    with TemporaryDirectory(dir='/tmp',prefix='evonav-source-') as tmp:
        with ZipFile(path) as z:z.extractall(tmp)
        subprocess.run([sys.executable,'-IBS','check.py','--checkout',str(ROOT)],cwd=Path(tmp)/PREFIX,check=True)


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('--final',action='store_true')
    release=parser.parse_args().final
    dest=(DELIVERY if release else OUT/'reproductions')/(PREFIX+'.zip')
    dest.parent.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir='/tmp',prefix='evonav-zip-') as td:
        f=Path(td)/dest.name
        stage(f)
        buf=f.read_bytes()
        work=dest.with_suffix('.building')
        work.write_bytes(buf)
        work.replace(dest)
        print(dest.name,len(buf),sha256(buf).hexdigest())
