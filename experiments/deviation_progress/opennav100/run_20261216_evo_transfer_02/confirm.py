"""One inference stream, two online decisions, no use of the first test's observations."""
from setup_paths import *
from reconcile import alarms
import transfer,engine
from run_rxr import load_rgb
from score_next import collect

def digest():
    prior=read(FIRST/'frozen.json')
    assert prior['sources']==transfer.sources()
    return {p.name:sha(p.read_bytes()) for p in [*HERE.glob('*.py'),HERE/'reserved.json',
         HERE/'dev_metrics.csv',FIRST/'frozen.json']}

def lock():
    metrics={(int(r['version']),r['expert'],r['mode']):r for r in rows(HERE/'dev_metrics.csv')}
    for mode in ('strict','broad'):
        def delta(g,k):
            return float(metrics[58,g,mode][k])-float(metrics[50,g,mode][k])
        assert delta('all','gap')>0
        if mode=='strict':
            assert delta('all','hit')>=-2 and delta('all','early_hit')>=-2
        for g in ['asena','streamvln']:
            assert delta(g,'alarm')<=0
    put_once(HERE/'frozen.json',dict(version=58,sources=digest(),date=stamp(),seed=2,temperature=0))

def test():
    cfg=read(HERE/'frozen.json')
    assert cfg['sources']==digest()
    transfer.D=HERE
    cases,index=transfer.reserve_inputs()
    assert {c['key'] for c in cases}.isdisjoint({e['case'] for e in read(FIRST/'reserved.json')['rxr']})
    engine.base.image=load_rgb(index)
    init=engine.Reader.__init__
    def setup(self,*args):
        init(self,*args)
        self.http=transfer.LongAnswer(self.http)
    engine.Reader.__init__=setup
    original=engine.run
    def paired(reader):
        seen=[]
        for w in original(reader):
            seen.append(w)
            w['reconciled']=list(alarms(seen,cfg['version']))[-1]
            yield w
    engine.run=paired
    print(stamp(),'start',len(cases),cfg['version'])
    engine.batch([(c,None) for c in cases],TARGET/'test',50)
    print(stamp(),'done')
    collect(True)

if __name__=='__main__':
    if sys.argv[1:]==['lock']:lock()
    elif not sys.argv[1:]:test()
    else:raise SystemExit('confirm.py [lock]')
