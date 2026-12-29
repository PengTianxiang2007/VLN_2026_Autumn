"""Autonomous interruption and conditional handoff are reported on different denominators."""
import csv
from statistics import mean
from layout import *
from mechanism import metric


def natural(d):
    with (run('40')/'paired.csv').open() as f:
        raw=list(csv.DictReader(f))
    rows=[q for q in raw if q['stationary']==q['alternative']=='1']
    assert len(rows)==47 and sum((q['P']!=q['H']) or (q['B']!=q['V']) for q in rows)==26
    assert sum((int(q['P'])-int(q['H']))*(int(q['B'])-int(q['V']))<0 for q in rows)==4
    d.page('真实报警   /   实验 12、22、29、40','回到线上以后，换一段历史会改写结局吗',
        '冻结的 MOON 负责首次报警。机器人按已走过的动作反走，全程没有查询参考路径。297 条任务中，79 条有可行反走。事后核对时，47 条从线外回到线上且还要继续导航。')
    d.figure('natural')
    d.caption('图 9    一列是一道题，绿色表示成功，灰色表示失败。蓝线为加历史后救回，橙线为加历史后损失。同一朝向内图像、位置、原始全文、剩余预算和提示随机状态相同。两朝向的转向成本可以不同。')
    table_rows=[]
    for a,b,name in [('A','D','原生 / 原地复位'),('B','V','抵达，即刻交还'),('P','H','恢复旧朝向后交还')]:
        def show(k):
            n=sum(int(r[k]) for r in rows)
            return f"{n}/47   {100*n/47:.1f}%   {mean(float(r[k+'_spl']) for r in rows):.4f}"
        table_rows.append([name,show(a),show(b),sum(r[b]>r[a] for r in rows),sum(r[b]<r[a] for r in rows)])
    d.table(['条件','原生或冷启','原地复位或加历史','救回','损失'],table_rows,widths=[1.85,2.24,2.24,.63,.63],
            fontsize=9.0,row=20,gap=9)
    d.caption('每格为成功数、比例和含失败 SPL。第一行比较原生与报警点原地冷启，后两行是同一次物理纠偏后的输入对照。每次接入的八槽都来自报警前的锚点以前。')
    d.note('同一交还状态有明显分歧，平均增益却很小',
        '47 题中有 26 题在至少一个朝向发生成败翻转。四题在两个朝向上方向相反。OpenNav 上 11/20 题发生翻转，仍不足以支持固定补历史。有 32/47 题的锚点早于第八步，历史槽内会重复旧画面。')
    d.para('组别来自已观察过的开发与验证任务。少数条件跨执行补齐，已复核动作、相机和提示。改变后续生成次数仍会影响之后的随机流。实验 50 单独检查完全相同条件的重放差异。',size=10,color=DIM)

def alarms(d):
    q=read(BASE/'analysis/detector_pairs.json')
    a=q['all']['strict']
    assert q['all']['all']==a and a['n']==297 and a['alarm']=={'MI':53,'M':34,'I':48,'neither':162}
    d.page('偏航检测   /   实验 12、17、18','同一批轨迹，什么时候打断专家',
        'MOON 检查尚未执行的动作，MIA 从图像和指令判断是否偏航。两者分别监测相同的 297 条原版动作轨迹。报警后固定在原地重开会话，使用原始全文。保持原版一直走作为对照。')
    d.figure('alarms')
    d.caption('图 10    左表为任务数和原版及两种重启的成功数。右图每根柱是同一题中两种报警的时间差。两者都报警的 53 题中，39 题 MIA 更早，1 题同一时刻。颜色按各自重启后能否完成任务标注。')
    d.h('把提前介入的好处和额外打断的损失放在一起')
    with (BASE/'analysis/detector_pairs.csv').open() as f:
        raw=list(csv.DictReader(f))
    records=[]
    for stage,label in [('open','OpenNav'),('transfer','迁移'),('all','全组，含开发')]:
        r=[s for s in raw if stage=='all' or s['part']==stage]
        def show(k):
            v=sum(int(s[k]) for s in r)
            return f"{v}/{len(r)}   {v/len(r)*100:.1f}%   {mean(float(s[k+'_spl']) for s in r):.4f}"
        records.append([label]+[show(k) for k in ('moon_native','moon','mia')])
    d.table(['分组','原生','MOON 后重启','MIA 后重启'],records,widths=[1.23,2.17,2.17,2.17],row=21,fontsize=8.95,gap=11)
    d.para('共同报警时，MIA 重启比原版多成功 7 次。仅它报警的 48 题上又净损失 7 次。全组看两种重启策略，MIA 相对 MOON 救 22 损 25，按楼翻转 p=0.672。两种报警器的输入、校准与停止条件不同，该结果无法单独识别提前多少步最合适。',size=10.4,lh=16.8)
    d.note('一个用于选择指令进度的读数也要在报警处校验',
        'OpenNav 的 35 个 MIA 报警中，17 个已经离线。只有 13 个可在明确的人工标注段内核对，6 个同段。另 200 题有 28 个可核对，19 个同段。始终猜第一段分别命中 6、20 个。报警时的可靠性与整条轨迹的平均准确率可以不同。',warn=True)
    d.caption('MIA 的两批开发配对更新最终对所有情境都放行。冻结结果与原版逐题相同，OpenNav 为 52/100（52%，0.4558），另两组为 119/200（59.5%，0.5419）。只记一种局部反馈时选择全加历史，为 52/100（52%，0.4426）与 112/200（56%，0.4998）。后者为受限重放，使用不同位置的条件交还。')
