"""Compare 27B and both 35B variants on the same frozen native recordings."""
import csv
import json
from pathlib import Path
from statistics import mean

HERE=Path(__file__).resolve().parent
BF=HERE.with_name('run_20261227_qwen4_m192_01')
OLD=HERE.with_name('run_20261217_memory_04')

def read(*files):
    rows=[]
    for p in files:
        with p.open() as f:
            rows.extend(csv.DictReader(f))
    data={(x['group'],x['key']):x for x in rows}
    assert len(data)==len(rows)==500
    return data

def pct(x,n):
    return f'{x/n:.1%}' if n else '暂无'

def main():
    bf=read(BF/'paired.csv')
    fp=read(HERE/'paired.csv')
    old=read(OLD/'confirm_pairs.csv',OLD/'rxr_pairs.csv')
    assert bf.keys()==fp.keys()==old.keys()
    assert json.loads((OLD/'locked.json').read_bytes())['navigation_seed']==100
    for key,r in bf.items():
        assert all(r[k]==fp[key][k] for k in ['expert','episode','seed','success','spl','baseline27_alarm','baseline27_early','adaptive_checks','fixed10_checks'])
        assert all(r[k]==old[key][k] for k in ['expert','episode','success'])
        assert r['seed']=='100' and abs(float(r['spl'])-float(old[key]['spl']))<1e-7
        for field in ['alarm','early']:
            assert r['baseline27_'+field]==old[key]['M192_'+field]
    variants=[('27B','两阶段',bf,'baseline27'),('35B 原版','两阶段',bf,'adaptive'),
              ('35B FP8','两阶段',fp,'adaptive'),('35B 原版','每 10 步',bf,'fixed10'),('35B FP8','每 10 步',fp,'fixed10')]
    lines=['# M192 按导航专家比较偏航报警','',
        '以相同 seed 100 的原始轨迹为单位，每条轨迹每个版本至多记一次报警。原生录制共 500 条，每位专家各有 OpenNav 100 条和 RxR F 150 条。完整组自适应两阶段比较 27B、35B 原版 BF16 与官方 FP8。当前 27B 记录只覆盖两阶段。','',
        '总报警率以所有轨迹为分母，误报率以成功轨迹为分母，检出率以失败轨迹为分母，报警精确率以报警轨迹为分母。准确率指失败有报警或成功无报警的比例。以导航最终成败作标签，无法直接衡量逐步偏航真值。全程含拟停，途中仅统计拟停前。原始导航和纯监督共用相同动作和成绩。','',
        '[逐组统计 CSV](by_expert.csv) · [27B 历史评测](../run_20261217_memory_04/README.md) · [原版与 FP8 逐条配对](comparison.csv)']
    out=[]
    for panel in ['all','open','F']:
        for expert in ['asena','streamvln','all']:
            keys=[k for k,r in bf.items() if panel in ('all',k[0]) and expert in ('all',r['expert'])]
            n=len(keys)
            ok=sum(int(bf[k]['success']) for k in keys)
            spl=mean(float(bf[k]['spl']) for k in keys)
            assert len({(bf[k]['group'],bf[k]['episode'],bf[k]['expert'],bf[k]['seed']) for k in keys})==n
            lines.extend(['',f"## {dict(all='全部数据',open='OpenNav-100',F='RxR F')[panel]} · {dict(asena='ASENA',streamvln='StreamVLN',all='两位专家')[expert]}",'',
                f'原始导航和纯监督 SR 均为 {ok}/{n}（{pct(ok,n)}），含失败平均 SPL 均为 {spl:.6f}。','',
                '|范围|模型|激活|报警率|成功误报|失败检出|报警精确率|准确率|F1|',
                '|---|---|---|---|---|---|---|---|---|'])
            if panel=='all':print(expert,n,ok,n-ok,round(spl,6))
            for field,title in [('alarm','全程'),('early','途中')]:
                for name,clock,data,arm in variants:
                    tp=sum(int(data[k][arm+'_'+field]) for k in keys if data[k]['success']=='0')
                    fa=sum(int(data[k][arm+'_'+field]) for k in keys if data[k]['success']=='1')
                    tn=ok-fa
                    fn=n-ok-tp
                    alarms=tp+fa
                    counts=[(alarms,n),(fa,ok),(tp,n-ok),(tp,alarms),(tp+tn,n),(2*tp,2*tp+fa+fn)]
                    labels=['alarm_rate','fpr','recall','precision','accuracy','f1']
                    row=dict(panel=panel,expert=expert,scope=field,model=name,clock=clock,n=n,success=ok,
                             sr=ok/n,spl=spl,failures=n-ok,alarms=alarms,tp=tp,fp=fa,tn=tn,fn=fn)
                    row.update({label:a/b if b else None for label,(a,b) in zip(labels,counts)})
                    out.append(row)
                    cells=[title,name,clock]+[f'{x}/{y} ({pct(x,y)})' for x,y in counts[:-1]]+[pct(*counts[-1])]
                    lines.append('| '+' | '.join(cells)+' |')
                    if panel=='all' and (field=='alarm' or expert!='all'):
                        print(title,name,clock,alarms,fa,tp,*(pct(x,y) for x,y in counts))
    with (HERE/'by_expert.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    (HERE/'by_expert.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
