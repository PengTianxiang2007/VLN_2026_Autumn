"""Pair by benchmark, episode, expert and seed. Keep measured wall time separate from component sums."""
import csv
from common import MODEL, SCORES
import math
import statistics as stats
from common import PER_ARM,baselines,CLOCKS,DATASETS,EXPERTS,HERE,OUT,load,settled,tasks,utc,write

TIMES=('wall_s','reset_s','after_reset_s','archive_s','expert_s','expert_wait_s','expert_active_s','after_expert_s','execution_s','window_s','before_stop_s','terminal_s','without_stop_wait_s',
       'wait_s','policy_s','supervisor_s','engine_s','policy_overlap_s')

def distribution(xs):
    values=sorted(xs)
    return dict(mean=stats.mean(values),median=stats.median(values),
                p95=values[math.ceil(.95*len(values))-1],total=sum(values))

def aggregate(rows):
    n=len(rows)
    if not n:return dict(n=0)
    a=dict(n=n,steps=sum(r['steps'] for r in rows),checks=sum(r['checks'] for r in rows),
           calls=sum(r['calls'] for r in rows),takeovers=sum(r['takeovers'] for r in rows))
    for prefix in ('baseline_',''):
        s=sum(r[prefix+'success'] for r in rows)
        a[prefix+'success']=s
        a[prefix+'sr']=s/n
        a[prefix+'spl']=stats.mean(r[prefix+'spl'] for r in rows)
    for key in TIMES:a[key]=distribution([r[key] for r in rows])
    a['with_policy_overlap']=sum(r['policy_overlap_s']>0 for r in rows)
    a['with_expert_wait']=sum(r['expert_waits']>0 for r in rows)
    a['proposals_during_review']=sum(r['proposals_during_review'] for r in rows)
    a['expert_waits']=sum(r['expert_waits'] for r in rows)
    a['expert_wait_share']=a['expert_wait_s']['total']/a['expert_s']['total']
    a['wall_s_per_step']=a['wall_s']['total']/a['steps']
    a['supervisor_s_per_call']=a['supervisor_s']['total']/a['calls'] if a['calls'] else None
    a['window_over_execution']=a['window_s']['total']/a['execution_s']['total']
    for ok,metric in [(0,'failure_detections'),(1,'success_alarms')]:
        sub=[r for r in rows if r['success']==ok]
        a[metric]=dict(n=len(sub),any=sum(r['alarm'] for r in sub),early=sum(r['early'] for r in sub))
    return a

def report():
    SCORES.mkdir(exist_ok=True)
    old=baselines()
    rows=[]
    for c in tasks():
        base=old[c['tag']]
        assert base['episode']==c['episode'] and base['expert']==c['expert']
        for arm in CLOCKS:
            r=load(settled(arm,c))
            assert r['model']==MODEL and r['seed']==100 and r['takeovers']==0 and r['arm']==arm
            assert all(r[k]==c[k] for k in ['tag','episode','group','expert'])
            assert abs(r['wall_s']-r['execution_s']-r['window_s']-r['before_stop_s']-r['terminal_s'])<1e-6
            r.update(baseline_success=int(base['success']),baseline_spl=float(base['spl']))
            rows.append(r)
    assert len({(r['group'],r['expert'],r['episode'],r['arm']) for r in rows})==PER_ARM*len(CLOCKS)
    data={}
    lines=['# '+MODEL+' 在线纯监督耗时','',utc(),
           '','按同一导航 seed 100 配对。时间单位为秒，含失败轨迹。总耗时包含完整的拟停与结束等待。','',
           '|数据集|导航|监督|原版 SR|原版 SPL|在线 SR|在线 SPL|导航完成均值|专家等待|收尾|总均值|总中位数|总 P95|',
           '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for group in ['all',*DATASETS]:
        for expert in ['all',*EXPERTS]:
            selected=[r for r in rows if group in ('all',r['group']) and expert in ('all',r['expert'])]
            aa,bb=selected[::2],selected[1::2]
            assert all(x['tag']==y['tag'] and (x['arm'],y['arm'])==tuple(CLOCKS) for x,y in zip(aa,bb))
            common={x['tag'] for x,y in zip(aa,bb) if x['success'] and y['success'] and x['baseline_success']}
            panel=dict(same_actions=sum(x['actions']==y['actions'] for x,y in zip(aa,bb)))
            first,second=CLOCKS
            panel[second+'_minus_'+first+'_s']=distribution([y['wall_s']-x['wall_s'] for x,y in zip(aa,bb)])
            for arm,sub in zip(CLOCKS,(aa,bb)):
                v=aggregate(sub)
                panel[arm]=dict(all=v,joint_success=aggregate([r for r in sub if r['tag'] in common]))
                def sr(p):return f"{v[p+'success']}/{v['n']} ({100*v[p+'sr']:.1f}%)"
                wall=v['wall_s']
                lines.append(f"|{group}|{expert}|{arm}|{sr('baseline_')}|{v['baseline_spl']:.4f}|{sr('')}|{v['spl']:.4f}|"
                      f"{v['expert_s']['mean']:.2f}|{v['expert_wait_s']['mean']:.2f}|{v['after_expert_s']['mean']:.2f}|"
                      f"{wall['mean']:.2f}|{wall['median']:.2f}|{wall['p95']:.2f}|")
            data[group+'_'+expert]=panel
    tmp=SCORES/'timings.csv.tmp'
    with tmp.open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(SCORES/'timings.csv')
    write(SCORES/'summary.json',data)
    (SCORES/'results.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__': report()
