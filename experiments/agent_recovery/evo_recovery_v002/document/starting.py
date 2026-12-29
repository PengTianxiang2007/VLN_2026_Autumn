"""Recover the prior harness baseline and identify which handbacks were actually on route."""
from layout import *


def fraction(a):
    s=a['s']
    n=a['n']
    return f'{s}/{n}   {100*s/n:.1f}%   {a["spl"]:.4f}'


def old_runs(d):
    history=read(BASE/'history_summary.json')
    actual=read(run('01')/'summary.json')
    d.page('起点   /   历史 v001 与实验 01','旧系统救回了哪些任务',
        '先看已有的 OpenNav-100。冻结 StreamVLN 权重后，旧系统可以多次接管、修改指令，也可以不移动就交还。一次整轨成功可能来自避免误停、语言提示或实际回退。')
    d.h('历史整轨成绩')
    rows=[]
    for k,title in [('R2','原生 R2'),('Direct','直接接管'),('T2','三选一 T2'),('V2','允许试读 V2')]:
        a=history[k]['groups']['all']
        assert a['current']['n']==a['native']['n']==100
        rows.append([title,fraction(a['current']),f"{a['gained']}   /   {a['lost']}",f"{a['current']['steps']:.2f}"])
    d.table(['策略','成功数、SR、SPL','救回 / 损失','平均动作'],rows,
            widths=[1.48,2.12,1.2,1.05],row=20.5,highlight=(3,),gap=8)
    d.para('同题同种子比较。T2 共有 36 题实际接管，其中 27 题只在原地改写，9 题发生外部移动。两类分别净救回 11 题、4 题。这是各类实际接管的结局分布，不能用来推断强制另一类操作的效果。',size=10.3,lh=16.3,gap=9)
    d.h('重放首次有移动的交还，让同一位专家从该点自行走完')
    d.para('从起点逐步执行历史前缀，核对原始画面和未执行的动作队列。原生整轨为同题参考。其它三行的交还位置、方向、深度、剩余步数相同，重启时只改变输入文字。两个队列重合 29 题。',size=10.3,lh=16.3,gap=8)
    def fmt(k,arm):
        data=actual[k]['matched_stale' if arm=='stale' else 'all']
        return fraction(dict(data[arm],n=data['n'],s=data[arm]['success']))
    rows=[[name,fmt('direct',a),fmt('v2',a)] for a,name in
         [('native','原生整轨'),('stale','沿用中断会话和队列'),('original','重启并给原文'),('residual','重启并给旧系统改写')]]
    d.table(['分支','直接接管中的 45 题','V2 中的 29 题'],rows,widths=[1.45,1.85,1.85],
            row=20.5,highlight=(3,),gap=9)
    d.caption('改写相对原文，直接接管救 10 损 5，按楼检验 p=0.625。V2 救 11 损 4，p=0.375。V2 允许事先试读，可能有利于所选改写。提示里含重定位和下一步建议，进度是否准确仍待单独核验。')
    assert [actual[k]['returned_1.0']['n'] for k in ('direct','v2')]==[3,2]
    d.note('判断是否回线需要同时看接管前和交还后',
           '以距参考线 1 m 为界，两个队列中真正从线外走到线内的分别只有 3/45 与 2/29。其余包括始终靠近路线、调整终点和仍在线外。为了研究回线后能否接续，后文在受控实验中主动保证物理回归。',warn=True)
    d.caption('旧 RSI 运行仅有首轮 49 题可配对。原生 24/49（49.0%，0.4117），旧系统 31/49（63.3%，0.4662）。缺一题且无后续完整轮次，无法支持自进化结论。所有 SPL 均包含失败项。')
