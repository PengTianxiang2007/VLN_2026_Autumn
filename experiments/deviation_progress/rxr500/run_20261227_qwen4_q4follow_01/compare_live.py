"""Pair live timing on the frozen task ID, expert, dataset and seed, including failures."""
import csv,json
from pathlib import Path
from statistics import mean,median
here=Path(__file__).resolve().parent
old=here.with_name('run_20261227_qwen4_q4live40_01')
def read(folder,period):
    data={}
    for r in csv.DictReader((folder/'timings.csv').open()):
        assert r['model']=='Qwen4-35B-A3B-UD-Q4_K_M' and r['arm']==f'fixed{period}'
        key=tuple(r[t] for t in ['group','episode','expert','seed'])
        assert key not in data and r['seed']=='100' and int(r['takeovers'])==0
        data[key]=r
    assert len(data)==40
    return data
def stats(rows):
    def total(k):return sum(float(r[k]) for r in rows)
    def avg(k):return total(k)/len(rows)
    return dict(n=len(rows),success=int(total('success')),spl=avg('spl'),
        baseline_success=int(total('baseline_success')),baseline_spl=avg('baseline_spl'),
        wall=avg('wall_s'),from_frame=avg('from_first_frame_s'),wait=avg('expert_wait_s'),
        waiting_at_motion=avg('window_s'),waiting_at_stop=avg('before_stop_s'),
        wait_share=total('expert_wait_s')/total('after_reset_s'),tail=avg('after_expert_s'),
        checks=int(total('checks')),calls=int(total('calls')),steps=int(total('steps')),
        moving=sum(int(r['moves_during_review'])>0 for r in rows))
a,b=read(old,10),read(here/'online',15)
assert a.keys()==b.keys()
paired=[]
metrics=['success','spl','steps','checks','calls','wall_s','reset_s','from_first_frame_s','expert_s',
         'expert_wait_s','window_s','before_stop_s','after_expert_s','policy_overlap_s','alarm','early']
for k,r in a.items():
    t=b[k]
    base={f:r[f] for f in ('tag','group','expert','episode','seed','baseline_success','baseline_spl')}
    assert all(t[f]==v for f,v in base.items())
    base['same_actions']=int(r['actions']==t['actions'])
    for m in metrics:
        base['fixed10_'+m],base['fixed15_'+m]=r[m],t[m]
        base['delta_'+m]=float(t[m])-float(r[m])
    paired.append(base)
with (here/'paired_timing.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(paired[0]))
    w.writeheader()
    w.writerows(paired)
summary={}
lines=['# 单卡 Q4 每 10 步与每 15 步的在线比较','',
       '相同指令、数据集、专家和 seed 100 分别独立导航。每种间隔各 40 局，包含失败局。两种间隔分批运行，共享存储负载可能不同。另列动作完全相同的配对子集。','',
       '|专家|样本|间隔|历史 SR|历史 SPL|本次 SR|本次 SPL|总秒数均值|首帧后均值|专家等待|其中普通窗口|其中拟停窗口|收尾|监督问数|',
       '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
for e in ('all','asena','streamvln'):
    for same in (False,True):
        sel=[k for k in a if e in ('all',k[2]) and (not same or a[k]['actions']==b[k]['actions'])]
        if not sel:continue
        label='动作相同' if same else '全部'
        n=len(sel)
        v={}
        for name,data in [('fixed10',a),('fixed15',b)]:
            z=stats([data[k] for k in sel])
            v[name]=z
            def sr(k):return f"{z[k]}/{n}（{z[k]/n:.1%}）"
            lines.append(f"|{e}|{label}|{name}|{sr('baseline_success')}|{z['baseline_spl']:.4f}|{sr('success')}|{z['spl']:.4f}|"
                         f"{z['wall']:.2f}|{z['from_frame']:.2f}|{z['wait']:.3f}|{z['waiting_at_motion']:.3f}|"
                         f"{z['waiting_at_stop']:.3f}|{z['tail']:.2f}|{z['calls']}|")
        for m in ['wall_s','from_first_frame_s','expert_wait_s','after_expert_s']:
            diff=[float(b[k][m])-float(a[k][m]) for k in sel]
            v['delta_'+m]=dict(mean=mean(diff),median=median(diff),reduced=sum(x<0 for x in diff))
        summary[e+('/matched' if same else '/all')]=v
lines+=['','专家等待指上一次监督尚未完成而到达下一窗口或拟停的阻塞。最后动作后的收尾单列。所有时间单位为秒。差值按 15 步减 10 步计算。','',
        '[配对明细](paired_timing.csv) · [分组汇总](paired_timing.json) · [每 15 步在线](online/results.md) · [每 10 步在线](../'+old.name+'/results.md)']
(here/'paired_timing.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
(here/'paired_timing.md').write_text('\n'.join(lines)+'\n')
