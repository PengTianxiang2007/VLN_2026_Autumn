"""Report only the selected split. Compare on matched navigation IDs and seed, including failures."""
import csv
from statistics import mean
from experiment import HERE,OUT,G,load,save,utc,tag,q,panels
from core.evo_recovery.m192_memory import fields
def metrics(rows):
    d=dict(n=len(rows),success=sum(r['success'] for r in rows),mean_spl=mean(r['spl'] for r in rows))
    for field in ('alarm','early','stop_only'):
        for ok,suffix in [(0,'tp'),(1,'fp')]:
            a=[(r['base_'+field],r[field]) for r in rows if r['success']==ok]
            base=sum(x for x,y in a)
            new=sum(y for x,y in a)
            d[field+'_'+suffix]=dict(n=len(a),base=base,current=new,gained=a.count((0,1)),lost=a.count((1,0)))
    d['passed']=(d['alarm_tp']['current']>=d['alarm_tp']['base'] and d['alarm_fp']['current']<d['alarm_fp']['base'])
    return d
def score(phase,tasks,profiles):
    tags={tag(t) for t in tasks}
    originals={}
    with (G/'paired.csv').open() as f:
        for r in csv.DictReader(f):
            key=r['group']+'_'+r['key']
            if key in tags:originals[key]=r
    assert len(tasks)==len(originals)==len(tags)
    result={}
    all_rows=[]
    lines=['# Q4 固定 10 步检测输入对照 · '+phase,'',utc(),'',
           '与完整 M192 暂定方案比较，各自独立生成回答。全程包括拟停，途中仅含拟停前。每条轨迹每个指标至多计一次。箭头左侧是暂定方案，右侧是候选。','',
           '|版本|子集|共同 SR|共同 SPL|失败检出|成功误报|途中检出|途中误报|只在拟停首次误报|',
           '|---|---|---|---|---|---|---|---|---|']
    for name in profiles:
        rows=[]
        for c in tasks:
            k=tag(c)
            r=load(OUT/phase/name/k/'result.json')
            b=originals[k]
            assert r['model']==q.MODEL.name and r['seed']==2 and r['arm']=='fixed10'
            assert r['sha']==c['sha'] and r['expert']==c['expert']==b['expert'] and int(b['seed'])==100
            assert int(b['fixed10_checks'])==r['checks']==c['fixed10']
            assert fields(r['memory'])=={'progress','spatiotemporal','capture'}
            a=int(r['first'] is not None)
            early=int(r['early'])
            rows.append(dict(profile=name,tag=k,expert=c['expert'],episode=b['episode'],seed=100,
                 split=next(s for s,ids in panels.items() if k in ids),success=int(b['success']),spl=float(b['spl']),
                 base_alarm=int(b['fixed10_alarm']),alarm=a,base_early=int(b['fixed10_early']),early=early,
                 base_stop_only=int(b['fixed10_alarm'])-int(b['fixed10_early']),stop_only=a-early,
                 calls=r['calls'],retries=r['technical_retries']))
        groups={'all':rows}
        for agent in ['asena','streamvln']:groups[agent]=[r for r in rows if r['expert']==agent]
        if phase.startswith('full'):
            for s in panels:groups[s]=[r for r in rows if r['split']==s]
            groups['open']=[r for r in rows if r['split']!='frozen']
        result[name]={}
        for label,part in groups.items():
            d=metrics(part)
            result[name][label]=d
            n=len(part)
            ok=d['success']
            cells=[name,label,f'{ok}/{n}（{ok/n:.1%}）',f"{d['mean_spl']:.4f}"]
            for key in ('alarm_tp','alarm_fp','early_tp','early_fp','stop_only_fp'):
                s=d[key]
                size=s['n']
                cells.append(' → '.join(f'{i}/{size}（{i/size:.1%}）' for i in [s['base'],s['current']]) if size else '—')
            lines.append('| '+' | '.join(cells)+' |')
        all_rows.extend(rows)
    dst=HERE/phase
    dst.mkdir(exist_ok=True)
    with (dst/'paired.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(all_rows[0]))
        w.writeheader()
        w.writerows(all_rows)
    lines+=['','相同历史导航结果用于所有组，监督没有接管。晋级条件为本阶段全程误报数减少且失败检出数不降低。','',
            '[逐条结果](paired.csv) · [新增、丢失数量](summary.json)']
    save(dst/'summary.json',result)
    if phase=='diagnostic':
        lines[0]='# 开发集拟停输入诊断'
        lines[4]='两组均重放暂定方案的同一批拟停前回答，只重新生成拟停判断。左侧为已归档暂定方案。右侧 control 使用未改提示，D 使用锁定拟停提示。诊断不计作独立验证。'
        lines[-3]='仅用于分离拟停输入与前序回答波动的影响，不作为晋级依据。'
        for v in result.values():
            for r in v.values():
                for k in ['early_tp','early_fp']:
                    assert not (r[k]['gained'] or r[k]['lost'])
    (dst/'results.md').write_text('\n'.join(lines)+'\n')
