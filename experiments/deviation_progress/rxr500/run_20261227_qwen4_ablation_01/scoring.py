"""Matched full and reduced-memory FP8 comparisons. No scoring labels enter inference."""
import csv
from statistics import mean
from context import CLOCKS, FP8, HERE, engine, inputs, load, save, utc
from compare import read
from core.evo_recovery.m192_memory import fields

def score():
    paired=read(FP8)
    rows={}
    for arm,c,folder in engine.jobs(inputs()):
        base=paired[c['group'],c['key']]
        row=rows.setdefault((c['group'],c['key']),{k:base[k] for k in
                 ['group','key','expert','episode','seed','success','spl']})
        result=load(folder/'result.json')
        assert result['arm']==arm and result['clock']=='fixed10' and result['model']==engine.MODEL.name
        assert result['sha']==c['sha'] and result['expert']==base['expert']==c['expert']
        assert result['seed']==2 and int(row['seed'])==100
        assert int(base['fixed10_checks'])==result['checks']==c['fixed10']
        assert fields(result['memory'])==({'progress'} if arm=='no_spatiotemporal' else {'spatiotemporal'})
        row['checks']=result['checks']
        for k in ('alarm','early','calls','retries','first'):row['full_'+k]=base['fixed10_'+k]
        row.update({arm+'_alarm':int(result['first'] is not None),arm+'_early':int(result['early']),
                    arm+'_first':result['first']['end'] if result['first'] else '',
                    arm+'_calls':result['calls'],arm+'_retries':result['technical_retries']})
    assert len(rows)==500
    with (HERE/'paired.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(next(iter(rows.values()))))
        writer.writeheader()
        writer.writerows(rows.values())
    summary={}
    lines=['# FP8 每 10 步监督的模块消融','',utc(),'',
           '所有组使用相同的原生导航动作。全程统计包含拟停，途中统计只看拟停前。变化量为消融组减完整组，单位为百分点。','',
           '|数据集|专家|保留模块|原始及监督 SR|共同 SPL|失败检出|成功误报|途中失败检出|途中成功误报|调用数|',
           '|---|---|---|---|---|---|---|---|---|---|']
    names={'full':'完整','no_progress':'仅时空','no_spatiotemporal':'仅进度'}
    for group in ['all','open','F']:
        for expert in ['all','asena','streamvln']:
            sub=[r for r in rows.values() if group in ('all',r['group']) and expert in ('all',r['expert'])]
            for arm in names:
                n=len(sub)
                ok=sum(int(r['success']) for r in sub)
                spl=mean(float(r['spl']) for r in sub)
                v=dict(n=n,success=ok,sr=ok/n,spl=spl,calls=sum(int(r[arm+'_calls']) for r in sub))
                cells=[group,expert,names[arm],f'{ok}/{n} ({ok/n:.1%})',f'{spl:.6f}']
                for field in ('alarm','early'):
                    for label in (0,1):
                        values=[(int(r['full_'+field]),int(r[arm+'_'+field])) for r in sub if int(r['success'])==label]
                        size=len(values)
                        old=sum(a for a,b in values)
                        count=sum(b for a,b in values)
                        diff=100*(count-old)/size if size else None
                        v[field+('_fp' if label else '_tp')]=dict(n=size,hits=count,full=old,delta_pp=diff,
                            gained=values.count((0,1)),lost=values.count((1,0)))
                        suffix=f'，{diff:+.1f}' if size and arm!='full' else ''
                        cells.append(f'{count}/{size} ({count/size:.1%}{suffix})' if size else '暂无')
                lines.append('| '+' | '.join(cells+[str(v['calls'])])+' |')
                summary['/'.join([group,expert,arm])]=v
    save(HERE/'summary.json',summary)
    (HERE/'results.md').write_text('\n'.join(lines)+'\n')
