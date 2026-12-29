"""Index the actual fixed prompts and results from each small cohort."""
from stats import HERE,OUT,load,read,write,split,metrics
from collections import defaultdict
import sys,re
def collect(prefix):
    table=[]
    for p in sorted(HERE.glob(prefix+'[0-9]*.json'),key=lambda t:int(t.stem[len(prefix):])):
        if not (HERE/p.stem/'metrics.csv').exists():continue
        spec=load(p)
        phase=p.stem
        byvar={r['variant']:r for r in read(HERE/phase/'emission.csv')}
        for r in read(HERE/phase/'metrics.csv'):
            v=r['variant'];policy=spec['modes'][v]
            extra={k:val for k,val in byvar[v].items() if k!='variant'}
            table.append(dict(phase=phase,**r,**extra,position=policy['placement'],read_fork=int(policy['read']),rule=policy['rule']))
    write(HERE/(prefix+'_screen.csv'),table)
    return table
def main():
    dev=collect('dev');valid=collect('valid')
    samples={v['variant']:v for v in dev}
    assert len(samples)==len(dev)
    print(len(dev),'combinations',len({v['rule'] for v in dev}),'wordings',len({(v['rule'],v['position']) for v in dev}),'prompt designs',len(valid),'on 64')
    rows=[]
    for v in valid:
        version=v['variant'];p=samples[version]['phase'];q=v['phase']
        assert load(HERE/(p+'.json'))['modes'][version]==load(HERE/(q+'.json'))['modes'][version]
        d=load(OUT/p/(version+'.json'));e=load(OUT/q/(version+'.json'));assert not set(d)&set(e)
        g=metrics(version,{**d,**e},split['dev']+split['valid'])
        rows.append(dict(dev=p,valid=q,**g,valid_hit=v['located'],valid_negative=v['marked_negative'],valid_out=v['avg_out']))
    write(HERE/'pool88.csv',rows)
if __name__=='__main__':main()
