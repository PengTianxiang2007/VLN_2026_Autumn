"""Partition actual R2R training routes and only stage required simulator assets from the local archive."""
from collections import Counter
import argparse
from hashlib import sha256
import csv
import gzip
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import zipfile
import zlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(HERE.parent/'run_20261226_05_transfer')]
from partition import ASSET,key,stable,write

TRAIN=ASSET/'evo_train'
N=384
K=8


def words(e):
    return ' '.join(re.findall(r'\w+',e['instruction']['instruction_text'].casefold()))


def partition():
    def split(name):return json.load(gzip.open(ASSET/f'r2r/{name}/{name}.json.gz'))['episodes']
    a,b,c=[split(s) for s in ('train','val_seen','val_unseen')]
    scenes=lambda d:{Path(r['scene_id']).stem for r in d}
    assert len(a)==len({r['episode_id'] for r in a})==10819
    assert len(scenes(a))==61 and len(scenes(c))==11 and not scenes(a)&scenes(c)
    forbidden={words(e) for e in b+c}
    overlap=[e for e in a if words(e) in forbidden]
    routes={key(e) for e in b+c}
    seen=set(forbidden)
    acts=[]
    for e in sorted(a,key=lambda r:stable('evonav-lesson-text-v1',str(r['episode_id']))):
        k=key(e)
        if k in routes or words(e) in seen:continue
        routes.add(k)
        seen.add(words(e))
        acts.append(dict(eid=str(e['episode_id']),scene=k[0],route=stable('lesson-path',k),
                         text=stable('lesson-text',words(e))))
    acts.sort(key=lambda r:stable('evonav-lesson-order-v1',r['route']))
    assert len(acts)>=N*K
    selected=acts[:N*K]
    for i,s in enumerate(selected):
        s.update(block=i//N,rank=i)
    selected.sort(key=lambda t:(t['block'],t['scene'],int(t['eid'])))
    assert len(selected)==len({t['text'] for t in selected})==len({t['route'] for t in selected})
    assert len({t['eid'] for t in selected})==N*K
    used={t['scene'] for t in selected}
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=['block','rank','eid','scene','route','text'],lineterminator='\n')
    w.writeheader()
    w.writerows(selected)
    path=HERE/'partition.csv'
    write(path,buf.getvalue())
    report=dict(total=len(a),scenes=len(scenes(a)),used=len(used),train_text_hits=len(overlap),
       train_paths=len(set(map(key,a))),eligible=len(acts),excluded_unseen_scenes=sorted(scenes(c)),
       selected=N*K,per_block=N,buildings_per_block=[len({t['scene'] for t in selected if t['block']==i}) for i in range(K)],
       train_gzip=sha256((ASSET/'r2r/train/train.json.gz').read_bytes()).hexdigest(),
       manifest=sha256(path.read_bytes()).hexdigest())
    write(HERE/'selection.json',json.dumps(report,indent=1)+'\n')
    print(report)
    return used


def check(f,src):
    assert f.is_file() and not f.is_symlink() and f.stat().st_size==src.file_size
    with f.open('rb') as stream:
        crc=0
        for piece in iter(lambda:stream.read(2**20),b''):
            crc=zlib.crc32(piece,crc)
    assert crc==src.CRC,(f.name,crc,src.CRC)


def extract(used):
    out=[]
    with zipfile.ZipFile(ASSET/'mp3d_habitat.zip') as z:
        for scene in sorted(used):
            assert re.fullmatch(r'[a-zA-Z0-9]{11}',scene)
            folder=TRAIN/'mp3d'/scene
            folder.mkdir(exist_ok=True,parents=True,mode=0o700)
            assert folder.resolve()==TRAIN.resolve()/'mp3d'/scene
            for ext in ('.glb','.navmesh'):
                path=folder/(scene+ext)
                name=str(path.relative_to(TRAIN))
                member=z.getinfo(name)
                if not path.exists():
                    with tempfile.NamedTemporaryFile(dir=folder,prefix='.evonav-',delete=False) as f:
                        tmp=Path(f.name)
                        try:
                            with z.open(member) as src:
                                for piece in iter(lambda:src.read(2**20),b''):f.write(piece)
                            f.close()
                            check(tmp,member)
                            # Link creates the final entry atomically and never replaces a file.
                            os.link(tmp,path)
                        finally:tmp.unlink(missing_ok=True)
                else:check(path,member)
                out.append(dict(name=name,bytes=member.file_size,crc32=f'{member.CRC:08x}'))
            print('STAGED',scene,len(out)//2)
    write(HERE/'assets.json',json.dumps(out,indent=1)+'\n')
    print('files',len(out),'bytes',sum(r['bytes'] for r in out))


if __name__=='__main__':
    q=argparse.ArgumentParser()
    q.add_argument('--assets',action='store_true')
    opt=q.parse_args()
    chosen=partition()
    if opt.assets:extract(chosen)
