"""Measure individual paired changes against the 500 matching complete-memory Q4 recordings."""
import csv
from statistics import mean
from protocol import HERE, Q4, q, replay, load, save, utc
from compare import read
from core.evo_recovery.m192_memory import fields
def score(phase,tasks):
    output=HERE/phase
    rows=read(Q4)
    if phase=='no_memory':
        prior=read(HERE/'ablation')
        assert prior.keys()==rows.keys()
        for key,b in rows.items():
            assert all(prior[key][k]==v for k,v in b.items())
        rows=prior
    for arm,c,p in q.jobs(tasks):
        r=load(p/'result.json')
        b=rows[c['group'],c['key']]
        assert r['arm']==arm and r['model']==q.MODEL.name and r['seed']==2
        assert r['sha']==c['sha'] and r['expert']==c['expert']==b['expert'] and int(b['seed'])==100
        if phase=='no_memory':
            assert arm=='no_memory' and r['clock']=='fixed10' and 'memory' not in r
            assert r['checks']==int(b['fixed10_checks'])==c['fixed10']
        elif phase=='ablation':
            assert r['clock']=='fixed10' and r['checks']==int(b['fixed10_checks'])==c['fixed10']
            assert fields(r['memory'])==({'progress'} if arm=='no_spatiotemporal' else {'spatiotemporal'})
        else:
            assert arm in ('fixed5','fixed15') and r['checks']==c[arm]
            assert {'progress','spatiotemporal'}<=fields(r['memory'])
        b.update({arm+'_alarm':int(r['first'] is not None),arm+'_early':int(r['early']),
                  arm+'_calls':r['calls'],arm+'_checks':r['checks'],arm+'_retries':r['technical_retries'],
                  arm+'_first':r['first']['end'] if r['first'] else ''})
    with (output/'paired.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(next(iter(rows.values()))))
        w.writeheader()
        w.writerows(rows.values())
    names={'no_memory':'10 步无记忆','fixed5':'5 步完整记忆','fixed10':'10 步完整记忆','no_progress':'10 步去进度','no_spatiotemporal':'10 步去时空','fixed15':'15 步完整记忆'}
    title='10 步记忆消融' if phase in ('ablation','no_memory') else ('10 步与 5 步' if phase=='offline5' else '10 步与 15 步')
    lines=['# UD-Q4_K_M 离线对比 · '+title,'',utc(),'',
        '同一批 500 条原生导航录制，各组独立生成回答。每条最多记一次报警。全程包含拟停。括号中的变化为相对 Q4 每 10 步完整记忆的百分点变化。按最终成败统计。','',
        '|数据集|专家|监督|原始和回放 SR|共同 SPL|失败检出|成功误报|拟停前失败检出|拟停前成功误报|调用数|',
        '|---|---|---|---|---|---|---|---|---|---|']
    summary={}
    for group in ['all','open','F']:
        for expert in ['all','asena','streamvln']:
            batch=[r for r in rows.values() if group in ('all',r['group']) and expert in ('all',r['expert'])]
            modes=['fixed10','no_progress','no_spatiotemporal','no_memory'] if phase=='no_memory' else ['fixed10',*replay.CLOCKS]
            for arm in modes:
                n=len(batch)
                ok=sum(int(b['success']) for b in batch)
                v=dict(n=n,success=ok,sr=ok/n,spl=mean(float(b['spl']) for b in batch),
                       calls=sum(int(b[arm+'_calls']) for b in batch),checks=sum(int(b[arm+'_checks']) for b in batch),
                       retries=sum(int(b[arm+'_retries']) for b in batch))
                cells=[group,expert,names[arm],f'{ok}/{n}（{ok/n:.1%}）',f"{v['spl']:.6f}"]
                for field in ['alarm','early']:
                    for label in (0,1):
                        pairs=[(int(b['fixed10_'+field]),int(b[arm+'_'+field])) for b in batch if int(b['success'])==label]
                        size=len(pairs)
                        count=sum(y for x,y in pairs)
                        base=sum(x for x,y in pairs)
                        change=100*(count-base)/size
                        v[field+('_fp' if label else '_tp')]=dict(n=size,hits=count,baseline=base,delta_pp=change,
                            gained=pairs.count((0,1)),lost=pairs.count((1,0)))
                        diff=f'，{change:+.1f}' if arm!='fixed10' else ''
                        cells.append(f'{count}/{size}（{count/size:.1%}{diff}）')
                summary['/'.join((group,expert,arm))]=v
                lines.append('| '+' | '.join(cells+[str(v['calls'])])+' |')
    lines+=['','[逐条结果](paired.csv) · [配对变化明细](summary.json)']
    save(output/'summary.json',summary)
    (output/'results.md').write_text('\n'.join(lines)+'\n')
