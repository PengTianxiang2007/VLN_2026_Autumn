"""Frozen RxR replay. No access to scores or reference positions."""
from common import *
from engine import base,batch,Reader,check
from run_rxr import load_rgb

def reserve_inputs():
    plan=read(D/"reserved.json")
    assert sha((INDEX/"cohort500.json").read_bytes())==plan["cohort_digest"]
    pool={c["key"]:c for c in read(RXR/"cases.json")}
    assert len(pool)==500
    volumes={v["name"]:v for v in read(RXR/"verified.json")}
    sources={name:ref for ref,name in (line.split() for line in (INDEX/"SHA256SUMS").read_text().splitlines())}
    archive={}
    cases=[]
    for row in plan["rxr"]:
        key=row["case"]
        c=pool[key]
        assert str(c["episode_id"])==str(row["episode_id"])
        digest=c.pop("digest")
        assert sha(json.dumps(c,sort_keys=True).encode())==digest
        part=c["part"]
        assert c["tar_sha256"]==volumes[part]["sha256"]==sources[part]
        assert (TARS/part).stat().st_size==volumes[part]["size"]
        assert len(c["frames"])==len(c["actions"])+1
        assert set(c["actions"][:-1]) <= {1,2,3} and c["actions"][-1] in (0,1,2,3)
        assert c["instruction"] and c["instruction"].strip()==c["instruction"]
        archive[key]=(TARS/part,c["frames"],digest)
        cases.append(dict(key=key,actions=c["actions"],instruction=c["instruction"],
                          capture="archive/"+key))
    assert len(cases)==len(archive)==150
    return cases,archive


class LongAnswer:
    """Raise the JSON completion ceiling for long English prefix copies."""
    def __init__(self,client):
        self.client=client
    def open(self,req,**kwargs):
        data=json.loads(req.data)
        if len(data['messages'][1]['content'][0]['text'])>1000:
            data['max_tokens']=768
            req.data=json.dumps(data).encode()
        return self.client.open(req,**kwargs)

def sources():
    return {p.name:sha(p.read_bytes()) for p in [*D.glob('*.py'),D/'reserved.json',
       D/'dev_metrics.csv',Z/'locked.json',Z/'run_rxr.py']}

if __name__=='__main__':
    if len(sys.argv)==2:
        v=int(sys.argv[1])
        assert v in range(39,51)
        results={(int(r['version']),r['mode']):r for r in rows(D/'dev_metrics.csv') if r['expert']=='all'}
        for mode in ['strict','broad']:
            assert float(results[v,mode]['gap'])>=float(results[38,mode]['gap'])
        assert int(results[v,'strict']['early_hit'])>=int(results[38,'strict']['early_hit'])
        put_once(D/'frozen.json',dict(version=v,sources=sources(),date=stamp(),seed=2,temperature=0))
    cfg=read(D/'frozen.json')
    assert cfg['sources']==sources()
    cases,index=reserve_inputs()
    base.image=load_rgb(index)
    init=Reader.__init__
    def setup(self,*args):
        init(self,*args)
        self.http=LongAnswer(self.http)
    Reader.__init__=setup
    print(stamp(),'start',len(cases),cfg['version'])
    batch([(c,None) for c in cases],OUT/'test',cfg['version'])
    print(stamp(),'done')
