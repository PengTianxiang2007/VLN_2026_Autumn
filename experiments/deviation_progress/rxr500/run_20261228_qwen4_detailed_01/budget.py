"""Cost of the initial and route replies and availability at first alarm."""
from stats import HERE,OUT,folder,load,read,write,ThreadPoolExecutor,Counter
import sys
def inspect(arg):
    v,k,phase,r=arg
    p=folder(phase,v,k)
    d=load(p/'result.json')
    hist=d['memory']['spatiotemporal']
    out=Counter()
    if not r['success'] and r['alarm']:
        idx=next(i for i,w in enumerate(hist) if w['alarm'])
        assert hist[idx]==d['first']
        out['tp']=1
        for j,when in [(idx,'before'),(idx+1,'inclusive'),(len(hist),'ever')]:
            seen={f['at']:f for w in hist[:j] for f in w['forks']}
            out[when]=int(bool(seen))
            out[when+'_choice']=int(any(f.get('choice') for f in seen.values()))
        assert len(seen)==len(r['records'])
    for i in range(d['calls']):
        c=load(p/f'call-{i:04d}.json')
        item=c['input']
        if item['kind'] not in ('initial','segment'):continue
        out['turns']+=1;out['tokens']+=c['tokens'];out['input_tokens']+=c['prompt_tokens']
        if item['kind']=='segment':
            prior=item['data']['prior']
            if v=='T0':assert prior['latest_fork'] is None
            else:assert ('latest_fork' in prior)==(v=='T' or v.endswith('R'))
            out['read']+=int(bool(prior.get('latest_fork')))
        out['emitted']+=len(c['answer']['forks'])
    return out
def calculate(v,rows,sources):
    res=Counter()
    with ThreadPoolExecutor(10) as pool:
        for c in pool.map(inspect,[(v,k,sources[k],r) for k,r in rows.items()]):res.update(c)
    assert len(rows)==500 and res['turns']==3864
    return dict(variant=v,**{f:res[f] for f in ('turns','tokens','input_tokens','emitted','read','tp','before','inclusive','ever','before_choice','inclusive_choice','ever_choice')},
                mean_output=round(res['tokens']/res['turns'],2),mean_input=round(res['input_tokens']/res['turns'],2))
if __name__=='__main__':
    target,*vs=sys.argv[1:]
    if target=='control':vs=vs or ['AJ','T','T0']
    else:vs=vs or list(load(HERE/target/'plan.json'))
    reports=[]
    for v in vs:
        rows=load(OUT/target/(v+'.json'))
        if target=='control':sources=dict.fromkeys(rows,'control')
        else:sources={row['tag']:row['phase'] for row in read(HERE/target/'paired.csv') if row['variant']==v}
        result=calculate(v,rows,sources)
        print(v,result,flush=True);reports.append(result)
    write(HERE/target/'budget.csv',reports)
