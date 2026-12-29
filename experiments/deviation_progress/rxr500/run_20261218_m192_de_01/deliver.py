"""Create a small, self-contained score package after all trajectories are scored."""
from pathlib import Path
import csv,json,zipfile,shutil,re
from datetime import datetime
from statistics import mean
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[3]/'outputs/deviation_progress/rxr500'/HERE.name

def csvrows(name):
    with (HERE/name).open() as f:return list(csv.DictReader(f))
def fraction(n,d):
    n,d=int(n),int(d)
    return f'{n}/{d}（{n/d:.1%}）' if d else '—'
def names(g,e):
    return dict(unique_path='同参考路径只取一次',unique_endpoints='同起终点只取一次').get(g,g),dict(all='两位专家',asena='ASENA',streamvln='StreamVLN')[e]
def line(d):
    g,e=names(d['group'],d['expert'])
    return '| '+' | '.join([g,e,d['n'],fraction(d['alarm_fail'],d['fail']),fraction(d['alarm_success'],d['success']),
                   fraction(d['early_fail'],d['fail']),fraction(d['early_success'],d['success']),
                   fraction(d['success'],d['n']),f"{float(d['spl']):.4f}"])+' |'
def result():
    raw=csvrows('M192_DE_cases.csv');metrics=csvrows('M192_DE_metrics.csv')
    assert len(raw)==600 and len(metrics)==15
    m=dict(((a['group'],a['expert']),a) for a in metrics)
    both=m['D+E','all']
    assert int(both['checkpoints'])==4589 and int(both['live'])==int(both['calls'])
    for flag,metric in [('alarm','alarm'),('early','early')]:
        for val,k in [('1','success'),('0','fail')]:
            v=[r for r in raw if r['success']==val]
            assert len(v)==int(both[k])
            assert sum(int(r[flag])for r in v)==int(both[metric+'_'+k])
    body=['# M192 偏航识别补测 · RxR D 与 E','',
        '2026-12-18 UTC · 冻结模型、监督时钟、提示词和报警规则。共 300 个不同的英文导航任务，每条取 ASENA-VLN-4B 和 StreamVLN 各一份原始录制。每条录制的每个监督点都重新运行 Qwen3.8-27B-FP8，不使用旧版回答。不恢复、不升级规则、不做 RSI。','',
        '## 主结果','',
        '整条轨迹至少有一次报警记为 1。失败检出率以专家最终失败轨迹为分母，成功报警率以专家最终成功轨迹为分母。途中口径去掉拟 STOP 时的报警，保留相同的分母。失败轨迹不一定全都真正偏航，成功的轨迹也可能发生自纠。这些比例不能当作人工标注的逐段准确率。','',
        '| 批次 | 专家 | 录制数 | 全程失败检出 | 全程成功报警 | 途中失败检出 | 途中成功报警 | 原版与监督 SR | 平均 SPL |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    body.extend(line(m[g,e]) for g in ('D','E','D+E') for e in ['asena','streamvln','all'])
    body.extend(['',
        f"拟 STOP 审核为全程口径额外带来 {both['stop_first_fail']} 条失败检出和 {both['stop_first_success']} 条成功报警。此前已经报警、在停止时再次报警的录制只计一次。全程报警中，最终失败的比例为 {fraction(both['alarm_fail'],int(both['alarm_fail'])+int(both['alarm_success']))}。",
        '',
        '## 统计边界','',
        'D、E 两批都曾由项目旧版本使用。这是对固定旧录制的回顾性补测。核心指标按用户要求保留 600 条，不与 OpenNav 的开发数据或 RxR F 的 300 条冻结验证混在一起。专家原始动作不变，监督版沿用同一条原始录制，SR 与平均 SPL 和原版相同。SPL 包括失败。','',
        '两批共 300 条规范化后不同的指令和 300 个不同的 RxR 任务 ID。D 的 1995 与 7925 两条指令共用一条参考路径（按正反向合并）。D 的 2918 与 E 的 2147 拥有同一组无向起终点，路径不同。按 D 在前、E 在后及组内事先固定的任务顺序，每组重复只保留首个任务及其两条录制。','',
        '| 辅助统计 | 专家 | 录制数 | 全程失败检出 | 全程成功报警 | 途中失败检出 | 途中成功报警 | SR | 平均 SPL |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|'])
    body.extend(line(m[g,'all']) for g in ('unique_path','unique_endpoints'))
    body.extend(['','## 监督行为与运行开销','',
        f"- 共 {both['checkpoints']} 次监督，其中首次 600 次、后续途中 3,441 次、单独审核 STOP 548 次。另有 21 条在首次监督时就提出 STOP，31 条没有提出 STOP。没有主动补写停止帧。",
        f"- 共 {both['calls']} 次有效模型请求，平均 {float(both['mean_calls']):.2f} 次 / 条。{int(both['calls'])-int(both['checkpoints'])} 次属于对停止前近段画面的追加审核。途中必须连续两次判偏离，停止审核判错可以独立报警。",
        f"- 记录到 {both['off_without_alarm']} 次判偏离但未报警的监督事件，共触发 {both['alarm_events']} 次报警事件。多次报警不增加同一条轨迹的计数。",
        f"- 记录 {both['forks']} 处岔口，其中 {both['choices']} 处保存了所选分支。最终保留的子任务完成证据合计 {both['proof']} 项，子任务共 {both['goals']} 项。这些数字表示记录覆盖情况，判断语义是否正确还需对照原始图像。",
        f"- 按有效请求响应时长逐条相加，平均 {float(both['mean_s']):.2f} 秒 / 条，中位数 {float(both['median_s']):.2f} 秒。计入服务排队，排除任务等待其他阶段的时间。14 路并发共享一张卡，不能与单轨导航时延直接比较。",
        '',
        '## 复核方式','',
        '首轮混合请求遇到输出格式问题，整轮作废。正式运行按请求类型分阶段发送。复用同一条任务内已产生的回答和记忆，检查每步动作、时间、提示和历史证据的一致性后再继续。统计完成前单独保存盲表，再按专家、任务、场景与两套原始记录核对并关联成功标签。正式批无效返回单列，未把它们当成偏离、通过或任务失败。',
        '',
        f"正式批的技术错误记录为 {both['retries']} 条。原有记忆字段校验共记录 {both['errors']} 次回退，保留模型按既有规则处理后的判断。具体字段见表格。",
        '',
        '- M192_DE_cases.csv 为每条轨迹的明细。alarm 为全程是否报警，early 为拟停止前是否报警，terminal 为拟停止时是否报警，first_stop_only 为首次报警是否仅出现在拟停止，first 为空表示未报警。success 和 spl 为原专家结果。',
        '- checkpoints.csv 为逐次监督记录，可用 group 和 key 对应轨迹。verdict 记录模型判断，alarm 才是最终报警，reason 区分 route 和 stop。proof 记录进度证据的帧序号，按指令顺序排列。',
        '- M192_DE_metrics.csv 为两组、各专家及去重对照。detection、success_alarm 等列使用 0 到 1 的比例。routes_DE.csv 记录同路径、同端点关系。record.json 保留固定方法、清单和本次评分输入的摘要。',
        ''])
    data=HERE/'M192_RxR_DE_600.md';data.write_text('\n'.join(body))
    routes=[r for r in csvrows('routes.csv') if r['group'] in ('D','E')]
    with (OUT/'routes_DE.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(routes[0]));w.writeheader();w.writerows(routes)
    files=[data,HERE/'M192_DE_cases.csv',HERE/'M192_DE_metrics.csv',OUT/'checkpoints.csv',OUT/'routes_DE.csv',OUT/'record.json']
    package=OUT/'M192_RxR_DE_600.zip'
    with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files:z.write(p,p.name)
    with zipfile.ZipFile(package)as z:assert z.testzip() is None
    if Path('/mnt/data').is_dir():
        for p in files[:3]+[package]:shutil.copyfile(p,Path('/mnt/data')/p.name)
    print('archive',package.stat().st_size)
if __name__=='__main__':result()

