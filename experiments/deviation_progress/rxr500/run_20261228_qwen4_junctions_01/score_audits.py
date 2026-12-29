"""Score the fixed 96-window sample or a per-record spot check using saved outputs only."""
import sys
from collections import Counter
from dev_report import HERE,OUT,load,write,inside,FOLDER,timeline
from summarize import read_anchors,review_anchors
from variants import BATCHES

def windows(phase):
    refs=list(read_anchors('test'))
    print(len(refs),'windows from',len(set(i['tag'] for i in refs)),'recordings')
    assert len(refs)==96
    for r in refs:
        for field in ('clear','uncertain'):
            span=r[field]
            if not span:continue
            assert any(inside(v,span) for v in r['views']),(r['index'],field)
            assert all(r['start']<=int(p.split('-')[0])<=int(p.split('-')[1])<=r['end'] for p in span.split('/'))
        assert not any(r['clear'] and inside(t,r['clear']) and r['uncertain'] and inside(t,r['uncertain']) for t in r['views'])
    arms=FOLDER if phase=='control' else BATCHES[phase][1]
    a=[review_anchors(phase,v,'test') for v in arms]
    print(a)
    write(HERE/phase/'test_blind.csv',a)

def points(phase,variant):
    items=load(OUT/'audit'/(phase+'_'+variant+'_points.json'))
    lines=(HERE/phase/(variant+'_spotcheck.txt')).read_text().strip().splitlines()
    assert len(items)==len(lines)
    data=[]
    for pos,(r,line) in enumerate(zip(items,lines),1):
        number,label,note=line.split(' ',2)
        assert int(number)==pos and label in ('通过','存疑','误记')
        at=r['forks'][0]['at']
        assert at in r['views']
        origin=timeline(load(OUT/phase/variant/r['tag']/'result.json'))
        assert any(w['start']==r['start'] and w['views']==r['views'] and {'at':at} in w['forks'] for w in origin)
        data.append(dict(序号=pos,轨迹=r['tag'],窗口起点=r['start'],窗口终点=r['end'],记录帧号=at,判断=label,理由=note))
    print(phase,variant,len(items),len(set(r['tag'] for r in items)),Counter(r['判断'] for r in data))
    write(HERE/phase/(variant+'_spotcheck.csv'),data)

if __name__=='__main__':
    if len(sys.argv)==2:windows(sys.argv[1])
    else:points(*sys.argv[1:])
