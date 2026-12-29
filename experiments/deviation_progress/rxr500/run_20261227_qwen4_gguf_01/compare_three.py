"""Compare all three finished runs using the same frozen navigation outcomes."""
import csv
import json
from statistics import mean
from settings import FP8, HERE, digest
from compare import read, ORIG

def compare_three():
    variants={'BF16':ORIG,'FP8':FP8,'UD-Q4_K_M':HERE}
    assert len({digest(folder/'inputs.sha.json') for folder in variants.values()})==1
    data={v:read(folder) for v,folder in variants.items()}
    columns=['group','key','episode','expert','seed','success','spl']
    rows=[]
    for key,base in data['BF16'].items():
        for arm in ('adaptive','fixed10'):
            row={k:base[k] for k in columns}
            row.update(arm=arm,checks=base[arm+'_checks'])
            for name,model in data.items():
                r=model[key]
                assert all(r[k]==row[k] for k in columns) and int(r['seed'])==100
                assert r[arm+'_checks']==row['checks']
                for field in ['alarm','early','first','calls','retries']:
                    row[name+'_'+field]=r[arm+'_'+field]
            rows.append(row)
    assert len(rows)==1000
    with (HERE/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary={}
    lines=['# 同轨迹的三版本偏航评测','',
      '同一条轨迹由三个模型分别建立记忆。离线报警不会改变原始导航动作。全程计入拟停判定，途中仅统计拟停前报警。','',
      '|数据|专家|方式|权重|共同 SR|共同 SPL|全程失败检出|全程成功误报|途中失败检出|途中成功误报|',
      '|---|---|---|---|---|---|---|---|---|---|']
    for group in ('all','open','F'):
        for expert in ('all','asena','streamvln'):
            for arm in ('adaptive','fixed10'):
                subset=[r for r in rows if r['arm']==arm and group in ('all',r['group']) and expert in ('all',r['expert'])]
                ok=sum(int(r['success']) for r in subset)
                spl=mean(float(r['spl']) for r in subset)
                def rate(hits,n):
                    return f'{hits}/{n} ({hits/n:.1%})' if n else '暂无'
                for name in variants:
                    rec=dict(n=len(subset),success=ok,spl=spl)
                    cells=[group,expert,arm,name,rate(ok,len(subset)),f'{spl:.6f}']
                    for field in ('alarm','early'):
                        for outcome in ('0','1'):
                            part=[r for r in subset if r['success']==outcome]
                            hits=sum(int(r[name+'_'+field]) for r in part)
                            rec[field+('_fp' if int(outcome) else '_tp')]=dict(n=len(part),hits=hits)
                            cells.append(rate(hits,len(part)))
                    summary['/'.join([group,expert,arm,name])]=rec
                    lines.append('| '+' | '.join(cells)+' |')
    (HERE/'comparison.json').write_text(json.dumps(summary,indent=2)+'\n')
    (HERE/'comparison.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':
    compare_three()
