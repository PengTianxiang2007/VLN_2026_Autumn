"""Chinese presentation of the decoder intervention and its preassigned test."""
from layout import *
from mechanism import pair


def initial(d):
    info=read(run('48')/'initial.json')
    dev,new=info['open'],info['new']
    assert sum(q['cost']['executed'] for q in (dev,new))==907
    assert all(not q['reproduction']['affected'] for q in (dev,new))
    d.page('动作与后续状态   /   实验 48','如果第一批动作完全相同，历史还管用吗',
      '专家第一批决定右转还是前进，会让它看到不同的画面。只统计恰好做出相同动作的任务，会按干预结果筛样。这里主动把两种输入下的第一批输出设成完全相同，再让它们各自接着做。')
    d.h('先定输入，再指定首批输出，后续全部自由执行')
    d.para('C 只看当前图，H 额外给八个历史槽，R 用当前图填满同样的槽。每种输入都先正常解码。对每种组合，从同一物理前缀建立新会话，指定它必须生成哪一条完整的首批输出，包含结束标记。核对实际动作、位置序列后，不再限制任何后续决定。',gap=6)
    labels=['当前图','旧图','重复图']
    rows=[]
    for ctx,b,code in [(0,0,'CC'),(1,0,'HC'),(0,1,'CH'),(1,1,'HH'),(2,2,'RR'),(1,2,'HR'),(2,1,'RH')]:
        cells=[pair(new['scores'][v+'_'+code]) for v in ('aligned','side')]
        rows.append([labels[ctx],labels[b],*cells])
    d.table(['交还时的输入','首批输出来自','新增组 41 题对齐','相同题目侧转'],
         rows,widths=[1,1,1.7,1.7],fontsize=9.15,row=20,highlight=(1,3),gap=6)
    d.caption('新增组原版 '+pair(new['native'])+'，OpenNav 组原版 '+pair(dev['native'])+'。表内为成功数、SR 和平均 SPL。两组 492 条自然接续逐步复现。所有组合请求 1,148 条轨迹，首批相同的组合可以复用，实际跑了 907 条。')
    d.h('把观察到的朝向交互拆成两项')
    d.para('先固定首批来自当前图，再固定首批来自历史，两次都只换输入。把两次差异平均，得到固定首批后保留的效果。反过来固定输入、只换首批，可以得到另一项。分别算对齐减侧转，两项加起来恰好是原来的交互。',size=10.3,gap=7)
    rows=[]
    for cohort,q in [('OpenNav',dev),('新增组',new)]:
        for ctrl,name in [('C','冷启'),('R','重复')]:
            z=q['comparisons'][ctrl]
            rows.append([cohort,name]+[f"{z[k]['delta_sr']*100:+.2f}" for k in ('T','L','B')]+[f"{z['L']['p_scene_holm']:.4f}"])
    d.table(['组别','历史对照','总交互','固定首批','固定输入','校正 p'],rows,
        widths=[1.32,1.06,1.05,1.1,1.1,1],row=19.5,highlight=(2,),gap=6)
    d.caption('单位为百分点。p 只针对固定首批的那一项，每组两个对照分别按楼翻转并做 Holm 校正。这里的两组基线已知。另有事先指定的 63 题作主检验。')
    d.note('即使首批相同，会话内部留下的信息仍可能改变结局',
       '两组与重复图比较时，固定首批后的差异都不精确。415 次改变首批的独立执行中，65 次在首个分歧处指定了原概率低于 1% 的词元。给定的首批与原始会话可能冲突，不能把分解直接解释成模型理解了多少进度。',warn=True)
