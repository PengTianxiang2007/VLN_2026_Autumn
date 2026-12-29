"""Summarize only newly scored, seed-matched Q4 fixed-interval episodes."""
import csv,json,sys,os
from pathlib import Path
from statistics import mean
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.with_name('run_20261227_qwen4_live_01')))
from common import ROOT,load,write,utc,digest
from report import aggregate,distribution
period=int(os.environ.get('Q4_LIVE_PERIOD',10))
assert period in (5,10,15)
arm=f'fixed{period}'
dst=here if period==10 else here.with_name('run_20261227_qwen4_q4follow_01')/('online5' if period==5 else 'online')
root=ROOT/'outputs'/dst.relative_to(ROOT/'experiments')
panel=here/'panel40.json'
assert digest(panel)=='44576dbffe2ab7336676f9ba38d8d90096bba2487a50eff9f8030d68a843c899'
old={b['tag']:b for b in csv.DictReader((here/'baselines.csv').open())}
experts=['asena','streamvln']
def collect():
    data=[]
    for c in load(panel):
        k=c['tag']
        p=root/c['expert']/'gguf'/arm/k/'final.json'
        if not p.is_file():continue
        r=load(p)
        b=old[k]
        assert all(str(r[t])==str(c[t])==b[t] for t in ('tag','expert','group','episode'))
        assert r['model']=='Qwen4-35B-A3B-UD-Q4_K_M' and r['arm']==arm
        assert r['seed']==int(b['seed'])==100 and r['takeovers']==0
        assert 0<=r['expert_wait_s']<=r['expert_s']<=r['wall_s']
        assert abs(r['wall_s']-r['expert_s']-r['after_expert_s'])<1.e-6
        r.update(baseline_success=int(b['success']),baseline_spl=float(b['spl']))
        r['from_first_frame_s']=r['wall_s']-r['reset_s']
        data.append(r)
    assert len({(r['expert'],r['group'],r['episode'],r['seed']) for r in data})==len(data)
    return data

def stats(rows):
    a=aggregate(rows)
    if not rows:return a
    for key in ('reviews_with_progress','moves_during_review','alarm','early'):
        a[key]=sum(r[key] for r in rows)
    a['progress_episodes']=sum(r['moves_during_review']>0 for r in rows)
    a['nonstop_checks']=sum(r['checks']-r['actions'].endswith('S') for r in rows)
    a['label_changes']=sum(r['success']!=r['baseline_success'] for r in rows)
    a['expert_wait_nonzero']=distribution([r['expert_wait_s'] for r in rows if r['expert_waits']]) if a['with_expert_wait'] else None
    a['overlap_over_supervisor']=a['policy_overlap_s']['total']/a['supervisor_s']['total'] if a['calls'] else None
    a['from_first_frame_s']=distribution([r['from_first_frame_s'] for r in rows])
    a['active_wait_share']=a['expert_wait_s']['total']/a['after_reset_s']['total']
    a['per_step_expert_s']=a['expert_s']['total']/a['steps']
    return a

def rate(n,d):
    return f'{n}/{d}（{100*n/d:.1f}%）' if d else '—'
def summarize(data):
    result={}
    for e in ['all']+experts:
        filtered=[r for r in data if e=='all' or r['expert']==e]
        result[e]=stats(filtered)
        for s in (0,1):
            result[e+'_history_'+str(s)]=stats([r for r in filtered if r['baseline_success']==s])
    return result
def text_table(result):
    lines=['|专家|历史筛选|原版 SR|原版 SPL|本次 SR|本次 SPL|平均步数|每局总耗时|中位数|P95|专家等待|等待占比|收尾|',
           '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for e in ['all']+experts:
        for suffix,label in [('', '全部'),('_history_1','成功'),('_history_0','失败')]:
            a=result[e+suffix]
            n=a['n']
            if not n:continue
            lines.append(f"|{e}|{label}|{rate(a['baseline_success'],n)}|{a['baseline_spl']:.4f}|{rate(a['success'],n)}|{a['spl']:.4f}|"
                        f"{a['steps']/n:.1f}|{a['wall_s']['mean']:.2f}|{a['wall_s']['median']:.2f}|{a['wall_s']['p95']:.2f}|"
                        f"{a['expert_wait_s']['mean']:.2f}|{100*a['expert_wait_share']:.1f}%|{a['after_expert_s']['mean']:.2f}|")
    return lines

def final(data,res):
    assert len(data)==40
    for e in experts:
        assert res[e]['n']==20 and res[e]['baseline_success']==10
        assert load(root/e/'status.json')['phase']=='complete'
    assert all(r['calls']>0 for r in data)
    checks={}
    for e in experts:
        checks[e]=dict(ask=[],window=[],gap=[],stop=[],waiting=[],stop_waiting=[],stop_review=[])
    for r in data:
        e=r['expert']
        f=root/e/'gguf'/arm/r['tag']/r['session']/'events.jsonl'
        events=[json.loads(x) for x in f.read_bytes().splitlines()]
        reviews=[x for x in events if x['kind']=='review']
        starts=[x for x in events if x['kind']=='review_start']
        questions=[x for x in events if x['kind']=='inference']
        assert len(reviews)==len(starts)==r['checks'] and len(questions)==r['calls']
        checks[e]['ask'].extend(x['elapsed'] for x in questions)
        for i,(b,v) in enumerate(zip(starts,reviews)):
            assert (b['start'],b['end'],b['stop'])==(v['start'],v['end'],v['stop'])
            assert v['stop'] or v['end']-v['start']==period
            checks[e]['stop' if v['stop'] else 'window'].append(v['finished_s']-b['seconds'])
            # Older runs drained STOP at terminal. Only pre-commit waits block the expert.
            if v['stop'] and v['decided_at']==v['end']:
                checks[e]['stop_review'].append(v['wait_s'])
            if i+1<len(starts) and starts[i+1]['end']<r['steps']:
                wait=v['wait_s'] if v['barrier'] in ('next_window','next_stop') else 0.
                checks[e]['stop_waiting' if starts[i+1]['stop'] else 'waiting'].append(wait)
                checks[e]['gap'].append(starts[i+1]['seconds']-b['seconds']-wait)
    checks['all']={k:checks['asena'][k]+checks['streamvln'][k] for k in checks['asena']}
    for e,t in checks.items():
        v=res[e]
        v['intervals']={k:dict(n=len(x),positive=sum(s>0 for s in x),**distribution(x)) if x else dict(n=0) for k,x in t.items()}
        waits=t['waiting']+t['stop_waiting']+t['stop_review']
        assert abs(sum(waits)-v['expert_wait_s']['total'])<1e-5
        assert sum(x>0 for x in waits)==v['expert_waits']
    lines=[f'# Q4 每 {period} 步异步监督实测','',utc(),'',
           '40 局均独立导航，按 seed 100 配对。时间单位为秒。两组同时运行，Q4 只监督，不接管。历史成功与失败各占一半，实际成绩以本轮 Habitat 评分为准。所有均值均含失败局。','',
           '## 导航成绩和耗时','',*text_table(res),'',
           '每局总耗时从环境重置开始，到导航结束、末次监督返回并完成评分为止。排除首次加载和归档。等待占比为专家等待总时间除以截至最后动作的导航总时间。收尾计入总耗时，单列于专家等待之外。P95 取向上取整的秩。','',
           '## 从首帧开始计时','',
           '|专家|重置均值|重置最大值|首帧至最后动作均值|首帧至完成均值|首帧至完成中位数|专家等待占首帧至最后动作比例|',
           '|---|---|---|---|---|---|---|']
    for e in ['all']+experts:
        a=res[e]
        longest=max(r['reset_s'] for r in data if e in ('all',r['expert']))
        lines.append(f"|{e}|{a['reset_s']['mean']:.2f}|{longest:.2f}|{a['after_reset_s']['mean']:.2f}|"
                     f"{a['from_first_frame_s']['mean']:.2f}|{a['from_first_frame_s']['median']:.2f}|{100*a['active_wait_share']:.1f}%|")
    lines+=['','首局共享存储读取延迟较大。此表保留所有局，单独拆出环境重置到首帧落盘的时间。','',
           '## 并行程度','',
           '|专家|监督问数|每问均值|每局策略与监督重叠|监督期间有移动的局数|有移动的非拟停窗口|发生等待的局数|专家等待次数|到达下一普通窗口时等待合计|到达拟停窗口时等待合计|',
           '|---|---|---|---|---|---|---|---|---|---|']
    for e in ['all']+experts:
        a=res[e]
        lines.append(f"|{e}|{a['calls']}|{a['supervisor_s_per_call']:.3f}|{a['policy_overlap_s']['mean']:.2f}|"
                     f"{rate(a['progress_episodes'],a['n'])}|{rate(a['reviews_with_progress'],a['nonstop_checks'])}|"
                     f"{rate(a['with_expert_wait'],a['n'])}|{a['expert_waits']}|{a['window_s']['total']:.2f}|{a['before_stop_s']['total']:.2f}|")
    lines+=['','每问均值含输入处理和通信，一个监督窗口可能有多个问题。重叠按策略调用与监督请求的时间交集计算。是否移动依据动作提交时间。表中最后两列按监督窗口分类，若最后预算动作触发末次窗口，其后等待只算收尾。没有独立的串行对照，无法直接估计相对串行的加速倍数。','',
            '## 下一窗口的等待','',
            '|专家|普通窗口耗时均值|普通窗口耗时 P95|拟停窗口耗时均值|到下一普通窗口需等|到拟停需等|',
            '|---|---|---|---|---|---|']
    for e in ['all']+experts:
        x=res[e]['intervals']
        lines.append(f"|{e}|{x['window']['mean']:.2f}|{x['window']['p95']:.2f}|{x['stop']['mean']:.2f}|"
                     f"{rate(x['waiting'].get('positive',0),x['waiting']['n'])}|{rate(x['stop_waiting'].get('positive',0),x['stop_waiting']['n'])}|")
    lines+=['','上表的等待比例仅统计到达新窗口时等待上一轮的情况。拟停时，等待上一轮和执行 STOP 前等待本轮复核的时间均计入专家等待。历史记录中执行 STOP 后的等待仍计入收尾。','',
            '## 偏航报警','',
            '|专家|报警率|失败检出|成功误报|拟停前失败检出|拟停前成功误报|与历史成败不同的局数|',
            '|---|---|---|---|---|---|---|']
    for e in ['all']+experts:
        a=res[e]
        d,f=a['failure_detections'],a['success_alarms']
        lines.append(f"|{e}|{rate(a['alarm'],a['n'])}|{rate(d['any'],d['n'])}|{rate(f['any'],f['n'])}|"
                     f"{rate(d['early'],d['n'])}|{rate(f['early'],f['n'])}|{a['label_changes']}|")
    lines+=['','每局最多计一次报警。以本次导航最终成败作为代理标签，无法判断每一步的真实偏航。全程包含拟停判定。','',
            '[逐局统计](timings.csv) · [统计明细](summary.json) · [历史筛选名单](baselines.csv)']
    if period!=10:
        lines=[x.replace('首局共享存储读取延迟较大。','').replace('](baselines.csv)','](../../'+here.name+'/baselines.csv)') for x in lines]
    with (dst/'timings.csv').open('w') as out:
        w=csv.DictWriter(out,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
    write(dst/'summary.json',res)
    (dst/'results.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':
    data=collect()
    s=summarize(data)
    print(utc(),len(data),'/40')
    for line in text_table(s):print(line)
    if '--final' in sys.argv:final(data,s)
