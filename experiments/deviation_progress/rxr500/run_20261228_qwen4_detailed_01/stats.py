"""Post-inference counts. All labels and reference spans stay out of the worker."""
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv,json,sys,statistics,hashlib

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
AJ=HERE.with_name('run_20261228_qwen4_junctions_01')
T=HERE.with_name('run_20261228_qwen4_forkst500_01')
NR=HERE.with_name('run_20261228_qwen4_forksnoread500_01')
G=HERE.with_name('run_20261227_qwen4_gguf_01')
def load(p):return json.loads(p.read_bytes())
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(p,rows):
    if not rows:return
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def dump(p,data):
    p.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
split=load(HERE/'split.json')
panels={'dev':'dev8','valid':'valid2','test':'test1'}
members={k:panel for panel in panels for k in split[panel]}
assert len(members)==len(split['all'])==500
labels={r['tag']:r for r in read(T/'full/paired.csv') if r['variant']=='T'}
source={r['group']+'_'+r['key']:r for r in load(OUT.with_name(G.name)/'inputs.json')}
assert set(labels)==set(source)==set(members)
def folder(phase,v,k):
    if phase=='control':
        if v=='AJ':return OUT.with_name(AJ.name)/panels[members[k]]/v/k
        if v=='T':return OUT.with_name(T.name)/'full/T'/k
        if v=='T0':return OUT.with_name(NR.name)/'full/T_no_read'/k
        if v=='original':return OUT.with_name(G.name)/'fixed10'/k
        raise KeyError(v)
    return OUT/phase/v/k
def collect(item):
    phase,v,k=item
    p=folder(phase,v,k)
    d=load(p/'result.json');m=d['memory']
    hist=m['spatiotemporal'] if 'spatiotemporal' in m else m['temporal']
    assert d['sha']==source[k]['sha'] and len(hist)==d['checks']==int(labels[k]['checks'])
    assert d['seed']==2 and d['model']=='Qwen4-35B-A3B-UD-Q4_K_M'
    seen={}; windows=[]
    for w in hist:
        events=w['forks']
        windows.append([w['start'],w['end'],w['views'],sorted({f['at'] for f in events})])
        for f in events:
            at=f['at']
            if v!='AJ':
                assert set(f)=={'at','choice','exits','via'} and len(f['exits'])>=2
                assert (0<f['choice']<=len(f['exits']) and at<f['via']<=w['end']) or (f['choice']==f['via']==0)
            if at not in seen:
                assert at in w['views']
                seen[at]=dict(tag=k,start=w['start'],end=w['end'],views=w['views'],executed=w['executed'])
            x=seen[at]
            x.update(f,saved=w['end'],via_views=w['views'] if f.get('via') else [])
    records=sorted(seen.values(),key=lambda a:a['at'])
    errors=Counter(err for w in hist for err in w['errors'])
    meta=labels[k]
    return dict(tag=k,success=int(meta['success']),spl=float(meta['spl']),alarm=int(bool(d['first'])),early=int(d['early']),
                checks=len(hist),calls=d['calls'],retries=d['technical_retries'],rejected=errors['invalid_fork'],
                downgraded=errors['unverified_choice'],unsupported=errors['invalid_evidence'],records=records,windows=windows)
def judge(at,r):
    for field in ('clear','uncertain'):
        for i,span in enumerate(r[field].split(),1):
            for interval in span.split('/'):
                parts=list(map(int,interval.split('-')))
                if parts[0]<=at<=parts[-1]:return str(i) if field=='clear' else '?'
    return 'x'
def anchors(panel):
    refs=load(OUT.with_name(AJ.name)/'audit'/(panel+'.json'))
    lines=(AJ/(panel+'_review.txt')).read_text().strip().splitlines()
    assert len(refs)==len(lines)
    for i,(x,line) in enumerate(zip(refs,lines),1):
        n,clear,uncertain,basis=line.split(' ',3)
        assert int(n)==i
        yield dict(index=i,tag=x['tag'],start=x['start'],end=x['end'],views=x['views'],
                   clear='' if clear=='-' else clear,uncertain='' if uncertain=='-' else uncertain,note=basis)
def dev(rows):
    refs={r['tag']:r for r in read(AJ/'dev_review.csv')}
    q=Counter()
    for k,r in refs.items():
        matched=set()
        for f in rows[k]['records']:
            x=judge(f['at'],r)
            if x=='?':q['uncertain']+=1
            elif x=='x':q['wrong']+=1
            elif x in matched:q['repeat']+=1
            else:matched.add(x)
        q['located']+=len(matched);q['positive']+=len(r['clear'].split());q['located_tasks']+=bool(matched)
    return {k:q[k] for k in ('positive','located','located_tasks','wrong','uncertain','repeat')}
def blind(rows,panel):
    q=Counter()
    for r in anchors(panel):
        w=next(w for w in rows[r['tag']]['windows'] if w[0]==r['start'])
        assert w[1]==r['end'] and w[2]==r['views']
        pts=w[3];res=[judge(t,r) for t in pts]
        if r['clear']:
            q['positive']+=1;q['located']+=int(any(x.isdigit() for x in res))
        elif r['uncertain']:q['ambiguous']+=1
        else:
            q['negative']+=1
            q['marked_negative']+=bool(pts)
        q['uncertain']+=res.count('?');q['wrong']+=res.count('x')
        q['correct']+=sum(x.isdigit() for x in res)
    return {k:q[k] for k in ('positive','located','negative','marked_negative','ambiguous','correct','uncertain','wrong')}
def metrics(v,rows,ids):
    group=[rows[k] for k in ids]
    n=len(group);out=dict(variant=v,n=n,success=sum(r['success'] for r in group),spl=statistics.mean(r['spl'] for r in group))
    out['failure']=n-out['success']
    for mode in ('alarm','early'):
        for s,col in [(0,'tp'),(1,'fp')]:
            out[mode+'_'+col]=sum(r[mode] for r in group if r['success']==s)
    forks=[f for r in group for f in r['records']]
    out.update(stored=len(forks),coverage=sum(bool(r['records']) for r in group),choice=sum(bool(f.get('choice')) for f in forks),
               choice_tasks=sum(any(f.get('choice') for f in r['records']) for r in group),
               revised=sum(f['saved']>f['end'] for f in forks),**{k:sum(r[k] for r in group) for k in ['calls','checks','retries','rejected','downgraded','unsupported']})
    return out
def display(m):
    print('%-8s n=%d tp/fp=%d/%d early=%d/%d rec=%d on=%d pick=%d(%d) rev=%d drop=%d/%d'%(m['variant'],m['n'],m['alarm_tp'],m['alarm_fp'],m['early_tp'],m['early_fp'],m['stored'],m['coverage'],m['choice'],m['choice_tasks'],m['revised'],m['rejected'],m['downgraded']),end=' ')
    if 'located_tasks' in m:print('hit={located}/{positive} on={located_tasks} x/?/dup={wrong}/{uncertain}/{repeat}'.format(**m))
    elif 'positive' in m:print('hit={located}/{positive} neg={marked_negative}/{negative} ok/?/x={correct}/{uncertain}/{wrong}'.format(**m))
    else:print()
def run(phase):
    control=phase=='control'
    if control:arms=['AJ','T','T0'];panel='all';ids=split['all']
    else:
        spec=load(HERE/(phase+'.json'));panel=spec['panel'];ids=spec['include'];arms=list(spec['modes'])
        assert load(OUT/phase/'status.json')['phase']=='complete'
    (HERE/phase).mkdir(exist_ok=True);(OUT/phase).mkdir(exist_ok=True)
    metrics_rows=[]
    for v in arms:
        path=OUT/phase/(v+'.json')
        if not path.exists():
            with ThreadPoolExecutor(8) as pool:
                rows={r['tag']:r for r in pool.map(collect,[(phase,v,k) for k in ids])}
            dump(path,rows)
        else:rows=load(path)
        assert set(rows)==set(ids)
        report=metrics(v,rows,ids)
        if panel=='dev':report.update(dev(rows))
        if panel in ('valid','test'):report.update(blind(rows,panel))
        metrics_rows.append(report);display(report)
        if not control:
            expect=load(HERE/phase/'summary.json')[v]
            assert report['stored']==expect['forks'] and report['alarm_tp']==expect['alarm_failure'] and report['choice']==expect['choices']
    write(HERE/phase/'metrics.csv',metrics_rows)
    if control:
        for group in panels:
            samples=[]
            for v in arms:
                rows=load(OUT/phase/(v+'.json'))
                m=metrics(v,rows,split[group]);m.update(dev(rows) if group=='dev' else blind(rows,group))
                samples.append(m);display(m)
            write(HERE/phase/(group+'.csv'),samples)
    print('navigation',report['success'],'/',report['n'],round(report['spl'],6))
if __name__=='__main__':run(sys.argv[1])
