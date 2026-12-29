"""Bundle full OpenNav routes as a single local, network-free interactive replay."""
from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
from base64 import b64encode
import json
import csv

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[3]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
PUBLIC=ROOT.parents[2]/'EvoRecoveryNav'

def learning():
    folder,=BASE.parent.glob('run_*_42_interface_train')
    source=OUT.parent/folder.name
    with (folder/'paired.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==len(set(v['eid'] for v in rows))==239
    totals={'straight':dict(original=[0,0],history=[0,0]),'turned':dict(original=[0,0],history=[0,0])}
    events=[]
    marks=[]
    for stage in range(4):
        section=[v for v in rows if int(v['stage'])==stage]
        for i,v in enumerate(section):
            assert int(v['i'])==i and (v['sector']=='straight')==(int(v['angle'])<=45)
            pair=totals[v['sector']][v['arm']]
            y=int(v['chosen'])
            assert y in (0,1)
            pair[0]+=y
            pair[1]+=1
            events.append([int(v['angle']),int(v['arm']=='history'),y,v['eid'],stage+1])
        assert totals==json.loads((source/f'G{stage+1}.json').read_bytes())
        marks.append(len(events))
    assert marks==[69,127,189,239]
    return dict(marks=marks,events=events)


def main():
    p=ArgumentParser()
    p.add_argument('--preview',action='store_true')
    preview=p.parse_args().preview
    folder=OUT/('preview' if preview else 'atlas')
    items=json.loads((folder/'paths.json').read_bytes())
    assert len(set(r['eid'] for r in items))==len(items)==100
    for r in items:
        if not r['multiple']:
            r['bg']='data:image/png;base64,'+b64encode((folder/(r['eid']+'.png')).read_bytes()).decode()
        if preview:continue
        assert bool(r['alarm'])==(r['takeover'] is not None)
        if r['plan']:
            assert {'A','C','H','R'}==set(r['variants'])
            assert r['h']==r['t']+len(r['plan'])
    template=(BASE/'replay.template.html').read_text()
    assert template.count('__DATA__')==1
    data=json.dumps(items,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    assert template.count('__LEARN__')==1
    html=template.replace('__LEARN__',json.dumps(learning())).replace('__DATA__',data)
    if preview:html=html.replace('导航网格切片','导航网格切片 · 试排').replace('交还复盘','开发试排，非正式结果')
    target=OUT/'preview.html' if preview else PUBLIC/'OpenNav100_replay.html'
    target.write_text(html)
    print(target,target.stat().st_size,Counter(r['selected'] for r in items))

if __name__=='__main__':main()
