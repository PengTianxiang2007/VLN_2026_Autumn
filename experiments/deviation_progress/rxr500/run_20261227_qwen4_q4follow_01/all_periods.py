"""Join the three fixed cadences. Only compare like-for-like recordings or evaluation tasks."""
from pathlib import Path
import csv,json
from statistics import mean
here=Path(__file__).resolve().parent
paths={5:here/'online5',10:here.with_name('run_20261227_qwen4_q4live40_01'),15:here/'online'}
def indexed(p,k):
    with p.open() as f:rows=list(csv.DictReader(f))
    result={tuple(r[x] for x in k):r for r in rows}
    assert len(result)==len(rows)
    return result
def dump_csv(name,rows):
    with (here/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def rate(h,n):return f'{h}/{n}（{h/n:.1%}）' if n else '暂无'
def table(cells):return '| '+' | '.join(map(str,cells))+' |'
def base(rows,prefix=''):
    return [rate(sum(int(r[prefix+'success']) for r in rows),len(rows)),f"{mean(float(r[prefix+'spl']) for r in rows):.4f}"]
keys=['group','episode','expert','seed']
offline={p:indexed(here/f/'paired.csv',keys) for p,f in [(5,'offline5'),(15,'offline')]}
assert offline[5].keys()==offline[15].keys() and len(offline[5])==500
merged=[]
for key,row in offline[5].items():
    ref=offline[15][key]
    assert all(row[k]==ref[k] for k in [*keys,'key','success','spl']+[k for k in row if k.startswith('fixed10_')])
    merged.append({**{k:row[k] for k in [*keys,'key','success','spl']},
                   **{k:v for k,v in row.items() if k.startswith(('fixed5_','fixed10_'))},
                   **{k:v for k,v in ref.items() if k.startswith('fixed15_')}})
dump_csv('periods_offline.csv',merged)
lines=['# 单卡 Q4 每 5、10、15 步异步监督','',
       '完整 M192 记忆，每个间隔独立构建。仅改变监督间隔，拟停优先，纯监督，无接管。','',
       '## 500 条离线轨迹','',
       '同一批 seed 100 的原生动作，每局最多计一次报警。以最终导航成败作代理标签。全程计拟停，途中仅计拟停之前。成功率和 SPL 含全部录制。','',
       '|专家|间隔|共同 SR|共同 SPL|报警率|失败检出|成功误报|途中检出|途中误报|监督问数|',
       '|---|---|---|---|---|---|---|---|---|---|']
for e in ['all','asena','streamvln']:
    rows=[r for r in merged if e in ('all',r['expert'])]
    for p in paths:
        def count(field,success=None):
            part=[r for r in rows if success is None or int(r['success'])==success]
            return rate(sum(int(r[f'fixed{p}_'+field]) for r in part),len(part))
        lines.append(table([e,p,*base(rows),count('alarm'),count('alarm',0),count('alarm',1),count('early',0),
                            count('early',1),sum(int(r[f'fixed{p}_calls']) for r in rows)]))
live={p:indexed(d/'timings.csv',keys) for p,d in paths.items()}
assert live[5].keys()==live[10].keys()==live[15].keys() and len(live[5])==40
pairs=[]
for key,src in live[10].items():
    r={k:src[k] for k in [*keys,'tag','baseline_success','baseline_spl']}
    assert all(all(z[key][k]==v for k,v in r.items()) for z in live.values())
    r['same_actions']=int(len({z[key]['actions'] for z in live.values()})==1)
    for p,z in live.items():
        x=z[key]
        assert x['arm']==f'fixed{p}' and x['model']=='Qwen4-35B-A3B-UD-Q4_K_M' and int(x['takeovers'])==0
        for name in ['success','spl','steps','checks','calls','wall_s','reset_s','from_first_frame_s',
                     'expert_s','expert_wait_s','expert_waits','window_s','before_stop_s','after_expert_s',
                     'policy_overlap_s','moves_during_review','alarm','early']:
            r[f'fixed{p}_'+name]=x[name]
    pairs.append(r)
dump_csv('periods_online.csv',pairs)
lines+=['','## 每个间隔 40 局真实导航','',
        '历史原生记录中各专家分别 10 成功、10 失败。保留在线成败变化。三组分时运行，场景加载可影响耗时。另列动作序列完全相同的子集。时间以秒计，均值包括失败局。','',
        '|专家|样本|间隔|历史 SR|历史 SPL|实测 SR|实测 SPL|总时间|首帧至完成|专家等待|窗口等待|拟停等待|收尾|监督期间有移动|',
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
for e in ['all','asena','streamvln']:
    for same in (False,True):
        sel=[tuple(x[k] for k in keys) for x in pairs if e in ('all',x['expert']) and (not same or x['same_actions'])]
        if not sel:continue
        for p,db in live.items():
            rows=[db[k] for k in sel]
            avgs=[f'{mean(float(r[k]) for r in rows):.3f}' for k in ('wall_s','from_first_frame_s',
                 'expert_wait_s','window_s','before_stop_s','after_expert_s')]
            lines.append(table([e,'动作相同' if same else '全部',p,*base(rows,'baseline_'),*base(rows),*avgs,
                         rate(sum(int(r['moves_during_review'])>0 for r in rows),len(rows))]))
lines+=['','专家等待仅计仍在导航时等待上一轮的时间。普通窗口与拟停窗口分列。完全执行最后动作后等待监督的时间计入收尾。各轮均未测串行基线。','',
        '[离线逐条对照](periods_offline.csv) · [在线逐局对照](periods_online.csv) · [每 5 步在线](online5/results.md) · [每 10 步在线](../'+paths[10].name+'/results.md) · [每 15 步在线](online/results.md)']
(here/'periods.md').write_text('\n'.join(lines)+'\n')
