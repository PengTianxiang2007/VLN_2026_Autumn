"""Render a self-contained explanation. Read saved answers only, never query a model."""
import base64, csv, io, json, re, sys
from pathlib import Path
from PIL import Image
HERE_WEB = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE_WEB.parent/'run_20261216_evo_confirm_01'))
from cohorts import HERE, OUT, ROOT, read
from evaluate_profiles import verify, events
from choices import requirements
from runtime import Monitor, decide
from inputs import examples
DEST=OUT.parent/HERE_WEB.name
DEV=OUT/'development'
policies=verify()['policies']['v106']
cases=examples('dev')[0]

def frame(p):
    with Image.open(p) as src:
        im=src.convert('RGB')
        im.thumbnail((800,650),Image.Resampling.LANCZOS)
        buf=io.BytesIO()
        im.save(buf,format='JPEG',quality=88,optimize=True)
    return 'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()

def trace(k):
    c=cases[k]
    expert=k.split('-')[0]
    p=policies[expert]
    saved=read(DEV/'predictions'/(k+'.json'))['decisions']['v106']
    b=read(DEV/'json_pass'/(k+'.json'))
    primary=events(DEV/'json_pass'/(k+'.jsonl'))
    aux={(q['end'],q['job']):q for phase in ('binary','stage')
         for q in events(DEV/phase/(k+'.jsonl')) if 'error' not in q}
    repeats={r['t']:r for r in b['extra']['repeat']}
    def locate(ids,t,name):
        q=aux[t,name]
        assert t<=active and q['ids']==ids
        calls.append(q)
        return q
    def ask(ids,t,name,prompt,ctx):
        q=locate(ids,t,name)
        assert ctx==q['context']
        return round(q['lp'].get('No',q['floor'])-q['lp'].get('Yes',q['floor']),5)
    def classify(t,ids):
        return dict(t=t,lp=locate(ids,t,'stage')['lp'])
    m=Monitor(c['instruction'],requirements(p),ask,classify=classify)
    windows=[]
    pics=set()
    anchor=0
    prefix=''
    for i,w in enumerate(b['windows']):
        active=w['end']
        calls=[q for q in primary if q['end']==active]
        actions=c['actions'][w['start']:active]
        x=m.advance(w,actions,repeats.get(active))
        dec=decide(x,{'v106':p})['v106']
        assert dec['alarm']==(i in saved['alarms']) and dec['review']==(i in saved['watch'])
        assert abs(saved['scores'][i]-dec['score'])<1e-5
        seg=w.get('segment',{})
        if seg.get('valid'):
            anchor=active
            n=len(re.findall('[a-z0-9]+',seg['prefix'],re.I))
            words=list(re.finditer('[a-z0-9]+',c['instruction'],re.I))
            if n:prefix=c['instruction'][:words[n-1].end()] if n<len(words) else c['instruction']
        jobs=[]
        for q in calls:
            assert max(q['ids'], default=0)<=active
            jobs.append([q['job'],q['end'],q['ids'],q['seconds']])
            pics.update(q['ids'])
        assert calls[0]['job']=='movement'
        row=dict(t=active,s=w['start'],moves=''.join('SFLR'[a] for a in actions),
                 read=w['read'],prior=[z['frame'] for z in calls[0]['data']['prior']],
                 seg=seg.get('verdict'),anchor=anchor,prefix=prefix,rep=repeats.get(active),
                 ends=list(m.front.lazy.ends),jobs=jobs,route=w['route_level'],endLevel=w['stop_level'],
                 **dec)
        row.update({n:x[n] for n in ('base','raw','n_seg','raw_strength','flags','stalled','trail','route_check',
                     'prior_checks','position','nearby','arrival','stage','final','gap') if n in x})
        windows.append(row)
        print(k,active, row['base'], row['seg'], row['anchor'],row['score'],[j[0] for j in jobs])
    assert sum(len(w['jobs']) for w in windows)==saved['requests']
    assert abs(sum(j[-1] for w in windows for j in w['jobs'])-saved['service_s'])<.002
    print(row['read']['stop'],row['position'],row['nearby'],row.get('stage'))
    return dict(key=k,text=c['instruction'],windows=windows,requests=saved['requests'],secs=saved['service_s'],
                pics={i:frame(ROOT/c['capture']/f'{i:04}.png') for i in sorted(pics)})

data=[trace(k) for k in ['streamvln-247','asena-670','asena-1406']]
metrics=[r for r in csv.DictReader((HERE/'metrics_long.csv').open())
         if r['batch'] in ('E','replay') and r['version']=='v106' and r['mode'] in ('strict','wide')]
assert len(metrics)==12
text=(HERE_WEB/'template.html').read_text()
for ext in ['css','js']:
    text=text.replace('/*METHOD_'+ext.upper()+'*/',(HERE_WEB/('method.'+ext)).read_text())
DEST.mkdir(exist_ok=True,parents=True)
(DEST/'index.html').write_text(text.replace('/*DATA*/',json.dumps([data,metrics],ensure_ascii=False,separators=(',',':')).replace('</','<\\/')))
