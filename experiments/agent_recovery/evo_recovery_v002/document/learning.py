"""Post-training pages for the fixed approaches and their feedback."""
import csv
from layout import *
from mechanism import pair


def items(path):
    with path.open() as f:return list(csv.DictReader(f))


def coverage(d):
    b=BASE/'analysis'
    stats=[x for x in items(b/'support_blocks.csv') if x['study']=='35']
    angles=[x for x in items(b/'support_scores.csv') if x['study']=='35']
    assert len(stats)==4 and len(angles)==52
    assert sum(int(x['tasks']) for x in stats)==1536 and sum(int(x['moves']) for x in stats)==175
    d.page('动作反馈   /   实验 35','第一批学到 60°，之后还能改主意吗',
      '1536 条训练路线里发生 202 次报警。175 次真的执行反走，142 次有可用的动作反馈。第一批学习以后，表内仍有分数变化，决定却不再改变。')
    d.figure('support')
    d.caption('图 13    左图按 15° 分箱，角度落在边界时计入右侧。第一批 40 条中有 30 条低于 60°，后三批 102 条里一条也没有。右图是四次更新之后的表，左侧五个点完全重叠。')
    d.h('后来的哪条经历，能改变 45° 和 60° 的排名')
    d.para('当交还方向与回指报警点的夹角小于门槛时，复访给这个门槛加一，远离减一。低于 45° 时两者一起动，达到 60° 时两者都不动。因此只有落在 45° 至 60° 之间的有效观测会改变两者的分差，含左端点，不含右端点。')
    rows=[]
    for r in stats:
        scores={q['threshold']:q['after'] for q in angles if q['batch']==r['batch']}
        assert scores['45']=='16' and scores['60']=='20' and r['next']=='60'
        rows.append(['第 '+r['batch']+' 批',r['moves'],r['revisit'],r['away'],r['unknown'],scores['45'],scores['60'],scores['75']])
    d.table(['每批 384 题','反走','复访','远离','未知','45°','60°','75°'],rows,
            widths=[1.55,1,1,1,1,1,1,1],row=20.6,gap=8)
    d.caption('三个角度列为累计分数。第一批 60° 领先 45° 四分，这个优势一直没变。后三批的反馈主要降低了更大角度的分数。')
    d.note('没有看到反例，也可能因为控制器不再尝试',
       '更一般地，如果没有低于当批阈值的有效观察，所有较小阈值就都无法反超。28 中阈值两次下调，恰好发生在动作上限使它无法达到目标角度的批次，当时分别有两条和一条这样的反馈。',warn=True)

def explore(d):
    stats=items(run('56')/'support.csv')
    diff=[r for r in items(run('56')/'gaps.csv') if r['candidate']=='45']
    summary=read(run('56')/'train_summary.json')
    assert [int(q['after']) for q in diff]==[2,2,1]
    assert sum(int(v['randomized_support']) for v in stats)==26
    d.page('探索补验   /   实验 35、56','给初始规则一次被推翻的机会',
       '在第 2 至第 4 批中提前抽出约三分之一的训练路线，用最初的 0° 纠偏方式收集反馈。学习器仍只看到一种实际执行的动作。其余任务按上一批发布的角度运行。')
    d.h('373 条抽中路线，只有 27 次真正改变动作')
    cells=[]
    for s,g in zip(stats[1:],diff):
        cells.append(['第 '+str(int(s['k'])+1)+' 批',s['randomized'],s['randomized_physical'],s['new'],
                      s['lower'],g['n'],g['after']])
    d.table(['每批 384 题','抽中','有反走','新动作','低角有效','45° 至 60°','分差'],cells,
             widths=[1.43,.89,1.,1.,1.21,1.35,.76],row=21.3,fontsize=9.35,gap=7)
    d.caption('低角有效指在 60° 以下交还且有可判结果。倒数第二列为含 45°、不含 60° 的子集。末列是更新后 60° 分数减 45° 分数，第一批结束时为 4。')
    d.para('27 个不同的计划都从起点重新跑。报警时间、锚点、像素前缀、悬空提议和原反走计划全部一致。26 条新反馈中 20 条复访、6 条远离。它们全部是探索带来的有效观察，排除了动作上限使原本的 60° 无法实现的情况。')
    d.h('真实尝试能否改变最有竞争力的选择')
    d.para('原来后面三块没有一次能改动 45° 与 60° 的分差。探索后有 3 次，均远离报警点。分差缩到 1。G4 的五个低角分数从 0、10、16、16、20 改成了 0、18、31、33、34。两者都以 60° 为最优，部署执行相同命令。')
    totals=summary['all']
    d.table(['同一批训练路线','成功数、SR、SPL','对原版救 / 损','外部动作'],[
        ['原生专家',pair(totals['native']),'基准','0'],
        ['逐批贪心',pair(totals['prior']),'35 / 44','7,655'],
        ['逐批探索',pair(totals['explore_live']),'32 / 41','7,765']],
        widths=[1.35,2.55,1.35,1.07],row=21.,highlight=(2,),gap=7)
    d.caption('两种训练方案之间有 6 次救回、6 次损失。新增 27 次整题执行耗时 1,086 秒，另 1,509 条为相同命令复用。这些任务有跨批依赖，训练数据内的比较只作解释。')
    d.note('分数变了、所选规则变了、任务改善了，三项要分别报告',
       '本次已证实可以观察到过去错过的角度。最终分数不同，最优规则没变。即使冻住后在新场景得分高于原版，这个成绩也不能归为增加探索带来的提升。',warn=True)

def selectivity(d):
    p=read(BASE/'analysis/population_train.json')['train']
    assert p['all']['alarm']==202 and p['never_left']['alarm']==48 and p['U']['alarm']==117
    d.page('报警代价   /   实验 35、42','26 次损失来自原版全程都没偏离的任务',
       '原版成功 1304 题，逐批策略成功 1295 题。把两者结果不同的 79 题拆开看。按原版全程是否曾越过参考路线 1 m 分组，发生过偏离的任务净增 17，从未越界的任务净损 26。')
    d.figure('selectivity')
    d.caption('图 16    原版走完后才分组。越界后，另按参考辅助回线并追加 6 次转向的协议来判断是否已进入 3 m 内、是否仍需前进、是否超预算。分组不要求在线方案成功纠正。')
    cells=[]
    for k,title in [('never_left','从未越界'),('near','回线已近终点'),('U','回线仍需前进'),('alarm','所有报警'),('all','全部任务')]:
        q=p[k]
        cells.append([title,pair(q['native']),pair(q['live']),str(q['alarm']),str(q['moves'])])
    d.table(['原版分组','原版成功、SR、SPL','干预成功、SR、SPL','报警','外部步'],cells,
            widths=[1.28,2.43,2.43,.59,.68],fontsize=8.7,row=19.7,highlight=(4,),gap=7)
    d.caption('前三行另有 7 条回线或附加转向超预算，原版成功 6 题，逐批策略成功 4 题。最后两行分别给出报警集合与全集，均包含前面各组的任务。')
    d.h('交还训练的样本，实际警报能覆盖多少')
    d.para('239 次受控非终局交还中，只有 117 题会触发判别器，101 题真的反走。只有 1 条恰好在越界时报警，4 条更早，112 条更晚。就算给出了相同的语言指令，实际恢复的位置和面向也可能很不一样。',size=10.45,gap=7)
    d.note('判断干预是否划算，要把本来会成功的任务算进去',
       '在从未越界的 1127 题里只触发 48 次。其中原版 47 次成功，干预后仅余 21 次。全程是否越界只能事后计算，这组数字无法直接用作放行条件。',warn=True)
