"""Matched observations, action effects and online readout limits for the Chinese report."""
from layout import *
from mechanism import metric,pair


def late(number):
    d,=BASE.glob(f'run_20261227_{number}_*')
    return d


def one_view(d):
    s=read(run('13')/'summary.json')['new']
    assert s['n']==41 and s['aligned_history']['success']==26 and s['side_history']['success']==8
    d.page('同一位置   /   第 1136 题','走回原路，下一步还取决于朝向',
      '这条指令要求从食品储藏室出去，穿过柜台与露台之间的区域再停下。原生专家偏离后，外部系统用参考路线引导机器人回到路线。此时仍距终点 8.96 米，不能靠立即停步得分。')
    d.figure('resume1136',maxheight=328)
    d.caption('图 5    同一位置的两幅实际观测。上排对齐，下排左转 90°。两种朝向使用相同指令与取帧规则。以距目标小于 3 米并发出 STOP 为成功。配图经事后选取，不能据此估计成功概率。')
    d.h('把最后六步的代价固定')
    d.para('专家在第 13 步越过一米阈值，外部系统纠偏至第 34 步。两种条件都再转六次。对齐组转三次再回转三次。侧向组同方向连续转六次。两边均在第 40 步交还，不把这六次转动的途中图像传给专家。')
    d.para('真实历史从第 34 步之前均匀取八个槽位。冷启只提供当前图。重复组保留历史接口，把当前图复制到八个槽。六个条件都使用同一条完整原文。每次由同一专家独立走到停止，没有碰到 500 步上限。')
    d.note('展示了交还依赖哪项条件',
      '面对正确的走廊，补充历史有助于前进。面对侧墙，同样的历史可能引导专家作出错误选择。转动也改变画面和接下来所需的动作，不能据此区分两种效应。')


def interactions(d):
    p=read(run('13')/'summary.json')
    a=read(run('41')/'summary.json')
    d.page('主机制检验   /   实验 13 和 41','补历史的效果随专家视角改变',
      '每条指令在两个方向分别跑三种输入。先在每个方向上计算历史减冷启，再算两项差值之差。把两个方向作为同一题配对。每行报告成功数、比例与含失败样本的 SPL。')
    rows=[]
    for title,z in [('新增 41',p['new']),('OpenNav 41',p['open']),('ASENA 22',a)]:
        for v,text in [('aligned','对齐'),('side','侧向')]:
            rows.append([title,text]+[pair(z[v+'_'+arm]) for arm in ('original','history','repeat')])
    d.table(['专家与组别','方向','冷启','真实历史','重复当前图'],rows,widths=[1.12,.59,2.04,2.04,2.04],
       aligns=['left','left','right','right','right'],highlight=(0,1),fontsize=8.65,row=19.5,gap=5)
    d.caption('前两组为 StreamVLN。原版新增 '+pair(p['new']['native'])+'，OpenNav '+pair(p['open']['native'])+'。ASENA 原版 '+pair(a['native'])+'。两位专家的样本有重叠。')
    d.figure('experts',maxheight=262)
    d.caption('图 6    第一行交互等于同组后两行交互之和。横线是按建筑重采样的 95% 区间。右侧是整栋楼同时翻转的双侧 p 值。楼数较少，区间与检验判定可以不一致。')
    d.note('能确认的是朝向与输入的交互',
        '新增 41 题中 17 正、2 负、22 平，净差 19/41。去掉任一分支达到上限的 9 题后，差值降为 31.25 点，按楼 p=0.125。这是按结果筛选的敏感性分析。单独比较历史和重复图，尚不能确定真实内容贡献了多少。',True)


def first_action(d):
    rec=read(run('32b')/'summary.json')
    q=read(late(47)/'initial.json')
    assert rec['plans']==984
    d.page('输入检查   /   实验 32b 和 47','历史槽本身就会改变专家的首动作',
        '把是否出现“历史观察”这句话与槽内的图像拆开。每个方向上比较空槽、重复当前图和真实早期图，分别保留和删除提示语。这里记录动作码的条件概率，不能用作导航成功率。')
    d.figure('probe',maxheight=245)
    d.caption('图 7    新增 41 题。上下文不变时加入八张重复图，首步前进的平均概率提高 41.61 个百分点。固定重复图再加入提示语，提高 1.29 点。固定提示语，把重复图换成真历史，反而下降 8.27 点。')
    d.h('只看第一批动作能否解释最终成败')
    items=[]
    for key,name in [('13_heading_new','新增 41'),('13_heading_open','OpenNav 41'),('41_asena_heading_open','ASENA 22')]:
        x=q[key]['history_minus_original']['combined']
        items.append([name,x['n'],x['flips'],x['same_first']['flips'],x['same_block']['flips'],x['common8']['flips']])
    d.table(['历史相对冷启','接续对数','成败不同','首步相同','首批相同','前八步相同'],items,
            widths=[1.38,1.,1.,1.,1.,1.1],highlight=(0,),row=20)
    d.caption('后三列均只统计成败不同者。第 210 题前 13 个实际动作相同，之后有历史时成功。第 40 题前 14 个动作相同，随后冷启成功。同一题两个方向不可当成两条独立路线。')
    d.para('在新增 41 题的历史和重复图之间，26 对成败相反，18 对首步相同，9 对连首批动作也相同。相反方向的差异会部分抵消。观测到后续分歧，不等于知道模型怎样表示进度。',size=10.5)
    d.note('复核口径',
        '32 首轮误读会话头，已作废。32b 跳过三个头部 token，984 次概率最高的动作码均与实际输出一致。首批相同本身是干预后的结果，实验 48 进一步主动固定整批输出。',True)


def stop(d):
    q=read(late(49)/'initial.json')
    z=q['26']['near']
    assert z['history']['ok1']==3 and z['cold']['exit_after_entry']==41
    d.page('终点行为   /   实验 26 和 49','交还时已经可以停下的 43 条路线',
        '在另外 200 题中，107 条曾离开参考路线，106 条完成外部纠偏。其中 43 条已经在目标半径内。允许专家自己发出 STOP，可以单独观察它能否留在目标附近并停步。')
    d.figure('stopping',maxheight=264)
    d.caption('图 8    横轴从交还后第 0 步起，显示前 64 步。青色为首次离开之前成功停下，浅色为仍在范围内行进，棕色为离开过一次或以上。图上棕色始终保留那些后来又成功的任务。')
    rows=[]
    for key,label in [('native','原版 A'),('cold','冷启，全文'),('history','历史，全文'),('cut','冷启，可裁即裁'),('history_cut','历史，可裁即裁')]:
        p=z[key]
        rows.append([label,metric(p),f"{p['spl']:.4f}"]+[p.get(a,'—') for a in ('ok1','ok16','exit_after_entry','exit_success')])
    d.table(['交还方式','成功率','SPL','首步停','16 步内停','曾离开','离开后成功'],rows,
        widths=[1.53,1.45,.83,.72,.94,.72,1.11],fontsize=9.0,highlight=(2,),row=20,gap=8)
    d.caption('首步和 16 步均只统计成功停止。A 指同一题未接受帮助的原版专家。在全部 106 次返回中，加入历史相对全文冷启多 48 个成功，其中 35 个来自这里，另 13 个来自 63 条仍需导航的任务。')
    d.note('谁在正确的区域内却没有停步',
        '冷启动时只有 1 条全程留在区域内并成功停止，另 2 条离开后又回来成功。还有 1 条一直未离开，却耗尽了预算。历史组 38 个成功全部发生在首次离开以前。此项为事后分析。')


def suffix(d):
    q=read(run('26')/'evaluation.json')['primary']
    assert q['n']==63 and q['known']==dict(n=53,inside=36,exact=29)
    d.page('进度记忆   /   实验 26','知道正确后缀有用，自己能选对吗',
        '现场只给进度模型 MIA 原始指令和截至交还的图像。把读出的当前子句映射回原文。找不到连续且唯一的匹配，或结果不删任何词时，一律保留全文。若裁剪，保留原句剩下的全部字符和停止条件。')
    d.h('一次接续只学习一个二元结果')
    d.para('开发用 109 条不同路线，每条只选早晚位置之一。前 55 条探索全文和裁剪，后 54 条按上一轮偏好选择，每三个排序号取一个反向探索。只看已提交的专家终局。学习器区分删去的词是否至少一半。对每种情况、每个选择只存尝试数和成功数。')
    d.para('109 条中只有 82 条能裁。冻结后只删短于一半的前缀，合并情境则可裁即裁。外测 63 条中 30 条能裁。53 处有明确标注，恒报词首命中 36 处，MIA 精确 29 处，缺失回退全文后 32 处。17 处应后移，预测后移 15 处，首词找准 6 处。')
    d.h('同一物理回归点的接续')
    rows=[]
    for k,label in [('native','原版 A'),('full','冷启全文'),('selected','冷启，按经验选择'),('cut','冷启，可裁即裁'),
                    ('warm_full','历史全文'),('warm_selected','历史，按经验选择'),('warm_cut','历史，可裁即裁')]:
        v=q[k]
        rows.append([label,metric(v),f"{v['spl']:.4f}",q['next32'].get(k,'—')])
    d.table(['交还条件','成功率','平均 SPL','32 步内到下一段'],rows,widths=[2,1.64,1,1.5],row=20.7,highlight=(2,4))
    d.caption('每条均距目标至少 3 米。下一段指下一可区分的人工标注段尾，按三维距离 1 米计。早、晚后缀的交换结果与这里的自主读出不同。物理纠偏仍然使用了参考路线。')
    d.para('若把两类返回以及未发生接管的任务都算在内，原版 119/200（59.5%，SPL 0.5419），经验选择加冷启 109/200（54.5%，0.4928），历史全文 155/200（77.5%，0.6746）。这仍是参考路线纠偏的结果。',size=10.3)
    d.note('主对照未显示文字选择优势',
        '与冷启全文相比，经验选择救回 3 条、损失 2 条。与固定裁剪相比，救回 0 条、损失 2 条。两项按题、按建筑做 Holm 校正后 p 均为 1。全文加历史的增益来自另一个输入变化，不能归给文字选择器。',True)
    d.para('本组共 63 次外部接管，1,374 个外部动作，含对照的不同接续共 186 次。所选分支从接管到评分合计 1,433 秒。完整 200 题、两种起点与计时明细见实验 26。',size=10.3,color=DIM)


if __name__=='__main__':
    d=Doc()
    for fn in [one_view,interactions,first_action,stop,suffix]:
        fn(d)
    d.save(WORK/'handoff.pdf')
