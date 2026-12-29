"""Read the same development prefixes through the live, one-window interfaces."""
import json,csv
from PIL import Image
import numpy as np
from bridge import HERE,PARENT,ROOT,OUT,cohort,sources
from live import LandmarkOnline
from run_supported import SupportedOnline
from adapter import Responses
from choose import verify,finalists
from compare_views import question


def demo(k,c,version,reference):
    ex=sources.expert(k)
    replies=Responses('open',k)
    requests=[]
    def ask(q):
        assert q['t']==replies.active
        assert 0<=min(q['ids'])<=max(q['ids'])==replies.active
        requests.append(q['t'])
        path=OUT/'reviews'/'open'/'timeline'/f"{k}-{q['t']}.json"
        return cohort.read(path)
    if version in finalists():
        with np.load(OUT/'text'/'open'/(k+'.npz')) as text:
            reader=LandmarkOnline(c['instruction'],ex,500,version,replies.ask,replies.stage,ask,text)
        example=HERE/'examples'/(k+'.json')
        example.parent.mkdir(exist_ok=True)
    else:
        reader=SupportedOnline(c['instruction'],ex,500,version,replies.ask,replies.stage)
        example=None
    with np.load(sources.DEST/'features'/'open'/(k+'.npz')) as f:
        gray=f['gray']
        feat=dict(zip(f['ids'],f['features']))
    def image(i,keep):
        if i>replies.active:raise ValueError('late view')
        return gray[i],feat[i] if keep else None
    def thumb(i):
        if i>replies.active:raise ValueError('late view')
        with Image.open(ROOT/c['capture']/f'{i:04d}.png') as im:
            return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
    first=None
    ctx=None
    for w in sources.source('open',k)['windows']:
        t=replies.active=w['end']
        d=reader.advance(w,c['actions'][w['start']:t],image,thumb)
        if first is None and d['alarm']:
            first=d
            ctx=reader.handoff_context() if example else reader.bank.handoff_context()
            assert ctx['at']==t and ctx['decision']['effective_at'] is None
            ctx['decision'].pop('seconds')
    row=reference[k,version]
    assert row['first']==(str(first['frame']) if first else '')
    assert row['reason']==(first['reason'] if first else '')
    assert row['checks']=='/'.join(map(str,requests))
    if example:
        if ctx is None:
            ctx=reader.handoff_context()
            ctx['decision'].pop('seconds')
        assert max(ctx['decision']['views'])==ctx['at']
        example.write_text(json.dumps(dict(expert=ex,version=version,alarm=first,
                     evidence_end=ctx['at'],context=ctx),indent=2,allow_nan=False)+'\n')
    print(k,version,requests,row['first'],row['reason'])


if __name__=='__main__':
    verify()
    data=dict(sources.fronts('open'))
    rows={(r['key'],r['version']):r for r in csv.DictReader((HERE/'cases_open.csv').open())}
    for key in ('streamvln-755','streamvln-546','asena-559','asena-1133'):
        for model in ('M13',*finalists()):
            demo(key,data[key],model,rows)
