"""Focused parity check: feed only a single completed block at a time."""
import json
from meter import loaded,OUT
from online import Frontier
from policies import flow
from inputs import base
from recurrence import Image,ROOT,np

def replay(items,jobs):
    for i,h,c,e in items:
        answers={}
        for kind in jobs:
            src=OUT/kind/'dev'/(i['key']+'.jsonl')
            if not src.exists():continue
            for row in map(json.loads,src.read_text().splitlines()):
                if 'error' not in row:answers[row['end'],row['job']]=row
        def ask(ids,t,name,prompt,ctx):
            row=answers.pop((t,name))
            assert row['context']==ctx and ids==row['ids'] and max(ids)==active
            return round(row['lp'].get('No',row['floor'])-row['lp'].get('Yes',row['floor']),5)
        def thumb(t):
            assert t<=active
            with Image.open(ROOT/c['capture']/f'{t:04d}.png') as im:
                return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
        def stage(t,ids):
            row=answers.pop((t,'stage'))
            assert max(ids)==active==t and ids==row['ids']
            return dict(t=t,lp=row['lp'])
        front=Frontier(ask,thumb,set(jobs)|{'global','near','far','local'},stage)
        expected=list(flow(h,c,e))
        for w,want in zip(h,expected):
            active=w['end']
            got=front.advance(w,c['actions'][w['start']:active])
            assert got==want,(i['key'],active)
        assert not answers and all(front.extra[k]==e[k] for k in jobs)
    print('Verified online prefix equivalence on',len(items),'development cases')
if __name__=='__main__':
    import sys
    jobs=['trail','end','repeat']+[j for j in ['ledger','stage'] if j in sys.argv]
    data=loaded('dev',jobs)
    replay(data[:4]+[next(x for x in data if not x[1][-1]['stop'])],jobs)
