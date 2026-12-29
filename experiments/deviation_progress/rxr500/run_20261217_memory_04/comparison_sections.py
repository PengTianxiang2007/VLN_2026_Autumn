"""Render the empirical tables used by the standalone method document."""
import csv,json
from pathlib import Path
from statistics import mean,median
from decimal import Decimal,ROUND_HALF_UP
from memory_effects import VARS
from cohort_night import OUT,HERE,ROOT,panel

EXPERT={'asena':'ASENA','streamvln':'StreamVLN','all':'合计'}
def hundredths(value):
    return str(Decimal(str(value)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP))
def rows(name):
    with (HERE/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))
def ratio(a,b):
    return f'{a}/{b}（{100*int(a)/int(b):.1f}%）' if int(b) else '无适用样本'
def stats(d):
    return {(r['version'],r['expert']):r for r in rows(d+'_metrics')}
def performance(name,main):
    metrics=stats(name)
    text=['| 专家 | 失败检出 | 成功报警 | 拟停前失败检出 | 拟停前成功报警 | 原版与监督版 SR | 含失败平均 SPL |',
          '|---|---:|---:|---:|---:|---:|---:|']
    for exp,label in EXPERT.items():
        r=metrics[main,exp]
        values=[ratio(r[item+'_'+y],r[y]) for item in ('alarm','early') for y in ('fail','success')]
        text.append('| '+' | '.join([label]+values+[ratio(r['success'],r['n']),r['spl']])+' |')
    return '\n'.join(text)

def references(name):
    text=['| 方法 | 失败检出 | 成功报警 | 拟停前失败检出 | 拟停前成功报警 | 每条完整请求数 | 每条到首报或结束 |',
          '|---|---:|---:|---:|---:|---:|---:|']
    for (v,e),r in stats(name).items():
        if e!='all':continue
        values=[ratio(r[item+'_'+y],r[y]) for item in ('alarm','early') for y in ('fail','success')]
        text.append('| '+' | '.join([v]+values+[hundredths(r['mean_calls']),hundredths(r['mean_until_first'])])+' |')
    return '\n'.join(text)

def diff(name,main,reference,*,early=False):
    effects=[r for r in rows(name+('_early_effects' if early else '_effects')) if r['version']==main and r['reference']==reference]
    s=[]
    for r in effects:
        label='失败检出' if r['outcome']=='fail' else '成功报警'
        s.append(f"{label}新增 {r['added']} 条、减少 {r['removed']} 条，净变化 {float(r['difference_pp']):+.1f} 个百分点，配对自举范围 [{float(r['low_pp']):+.1f}, {float(r['high_pp']):+.1f}]")
    assert len(s)==2
    return '。'.join(s)+'。'

def read_table(name='confirm_memory_effects',method='M39'):
    ablations=rows(name)
    out=['| 读取方式 | 输入发生变化的录制 | 失败检出 | 成功报警 | 拟停前失败检出 | 拟停前成功报警 | 相对完整版本新增／失去的失败检出 |',
         '|---|---:|---:|---:|---:|---:|---:|']
    names=dict(zip(['','-no_note','-no_fork','-no_proof','-none'],[method+' 完整','去掉上一次观察','去掉最近岔口','去掉进度回读','去掉以上三项动态回读']))
    for r in ablations:
        if r['expert']!='all':continue
        values=[ratio(r[item+'_'+y],r[y]) for item in ('alarm','early') for y in ('fail','success')]
        key=r['version'].removeprefix(method)
        changed='对照' if not key else r['inputs_changed']+'/200'
        out.append('| '+' | '.join([names[key],changed]+values+[r['added_fail']+'／'+r['lost_fail']])+' |')
    return '\n'.join(out)

def timing(versions):
    out=['| 方法 | 完整轨迹平均秒数 | 完整轨迹中位秒数 | 实际请求数 | 每次 HTTP 平均秒数 | JSON 问答平均秒数 | 单词元问答平均秒数 |',
         '|---|---:|---:|---:|---:|---:|---:|']
    for v in versions:
        dur=[];joint=[];binary=[]
        for r in rows(v+'_latency'):
            dur.append(float(r['wall_s']))
            folder=OUT/'latency_serial'/(v+'_'+r['key'])
            req=[json.loads(x) for x in (folder/'requests.jsonl').read_text().splitlines()]
            items=[part for event in req for part in event.get('parts',[event])]
            assert int(r['calls'])==len(items)
            for part in items:
                (joint if isinstance(part['answer'],dict) else binary).append(part['seconds'])
        assert len(dur)==10 and len(joint)+len(binary)>=40
        vals=[mean(dur),median(dur),len(joint+binary),mean(joint+binary),mean(joint) if joint else None,mean(binary) if binary else None]
        out.append('| '+v+' | '+' | '.join(str(x) if isinstance(x,int) else hundredths(x) if x else '无' for x in vals)+' |')
    return '\n'.join(out)

def model_use(name,v):
    r=next(x for x in rows(name+'_reads') if x['version']==v)
    return (f"在 {r['later']} 次后续途中检查里，{r['prior']} 次传入历史。"
            f"{r['proof_at_screen']} 次显示已完成进度的最新证据图，{r['branch_frame']} 次显示岔口画面，"
            f"{r['branch_two_frames']} 次同时显示岔口及其选路后画面。")


def branch_table(name):
    labels={'prior_off':'上次途中有冲突，复核全程','A':'阶段 A，复核末段',
            'B':'阶段 B，在目标附近','C':'阶段 C，错误分支等',
            'D':'阶段 D，已经走过','initial':'首轮即拟停','no_stop':'没有拟停'}
    lines=['| 进入哪条判断路径 | 录制数 | 其中失败 | 其中成功 | 到此处才首次检出失败 | 到此处才首次触发成功报警 | 加问次数 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows(name+'_branches'):
        if r['expert']!='all':continue
        marks=[r[k] for k in ('n','fail','success','first_stop_fail','first_stop_success','extra')]
        lines.append('| '+' | '.join([labels[r['state']]]+marks)+' |')
    return '\n'.join(lines)


def trace_text(name,main):
    c=next(r for r in rows(name+'_trace') if r['version']==main)
    def n(k):return int(c.get(k,0))
    return (f"全批共有 {n('windows')} 个检查点，{n('calls')} 次逻辑请求，比每个检查点各问一次多 {n('recheck')} 次。"
            f"联合更新 {n('joint')} 次，其中 {n('valid_evidence')} 次的观察引用了实际展示的帧。"
            f"在 {n('followup')} 次后续途中监督中，有 {n('read')} 次传入动态记忆，"
            f"{n('old_observation')} 次带有非空的上一次事实描述，{n('progress_read')} 次有旧进度证明，其中 {n('progress_frame')} 次也展示最后一个证明帧。\n\n"
            f"{n('with_fork')} 条录制至少记录过一次岔口，结束时共有 {n('forks')} 条岔口记录，"
            f"{n('choices')} 条带选择和后继帧。后续 {n('branch_read')} 次读到分支描述，{n('branch_frame')} 次也看到对应的岔口图。"
            f"在已经有分支选择的 {n('resolved_read')} 次回读中，{n('pair_read')} 次同时展示选择前后的两张图。次数按检查点统计，同一条分支可以读多次。\n\n"
            f"共切出 {n('goals')} 个子任务，结束时 {n('supported')} 项保留了证据帧。期间有 {n('shortened')} 次缩短证明列表、"
            f"{n('replaced')} 次改写原有证明位置，这两项可能重叠。{n('all_goals_claimed')} 条录制结束时填满了进度列表。"
            f"程序过滤了 {n('invalid_proof')} 次非法进度证据、{n('extra_proof')} 次超长进度列表、"
            f"{n('invalid_fork')} 条引用或备选项无效的岔口，并把 {n('unverified_choice')} 条缺少相应支持的选择退回未知。"
            f"以上是结构和读回统计，无人工语义真值。")


def by_subset(main):
    lines=['| RxR F 清单序号 | 专家 | 失败检出 | 成功报警 | 原版与监督版 SR | 含失败平均 SPL |',
           '|---|---|---:|---:|---:|---:|']
    for r in rows('frozen_panels'):
        if r['version']!=main or r['field']!='order':continue
        lines.append('| '+' | '.join([r['label'],EXPERT[r['expert']],ratio(r['alarm_fail'],r['fail']),
           ratio(r['alarm_success'],r['success']),ratio(r['success'],r['n']),r['spl']])+' |')
    return '\n'.join(lines)


def prior_table(group,main):
    lines=['| 版本 | 专家 | 失败检出 | 成功报警 | 拟停前检出 | 拟停前成功报警 | 平均请求数 |',
           '|---|---|---:|---:|---:|---:|---:|']
    for r in rows('historical_'+group):
        if r['version'] not in (main,'M13-lite'):continue
        f=int(r['n'])-int(r['success'])
        cells=[r['version'],EXPERT[r['expert']],ratio(r['alarm_fail'],f),ratio(r['alarm_success'],r['success']),
               ratio(r['early_fail'],f),ratio(r['early_success'],r['success']),hundredths(r['mean_calls'])]
        lines.append('| '+' | '.join(cells)+' |')
    return '\n'.join(lines)
