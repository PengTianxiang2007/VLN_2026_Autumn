"""Control position separately from heading, and navigation separately from stopping."""
from layout import *
from mechanism import pair


def turning(d):
    rec=read(BASE/'analysis/components.json')['37']
    q=rec['cells']
    assert [q[m+'H']['success'] for m in 'tuh']==[7,35,41]
    d.page('独立复核   /   实验 37','不移动车体，只转向，历史的作用还变吗',
      '另取 200 条原版轨迹。93 条没越过 1 m，1 条无法按规则返回。成功纠正的 106 条里有 63 条尚需前进，分布在 11 栋楼。从同一次偏航开始，改变何时交还。')
    d.figure('replication')
    d.caption('图 14    t 是第一次偏离，u 在 t 原地转到 h 的朝向，h 是完整回线并对齐后的位置。三处都用同一段原文、同一组 t 以前的八个槽。短历史允许重复。每个条件均在初始预算内。')
    table_rows=[]
    for k,name in [('t','首次偏离 t'),('u','原地对齐 u'),('h','完整回线 h')]:
        table_rows.append([name]+[pair(q[k+a]) for a in 'CHR'])
    d.table(['交还点','冷启 C','真实前缀 H','当前图重复 R'],table_rows,
             widths=[1.14,2.,2.,2.],row=20.4,fontsize=9.15,gap=7,highlight=(1,))
    d.caption('原版 13/63，20.6%，SPL 0.1606。表中 SR 和含失败 SPL 按题配对。u 平均转 6.9 步，完整回线平均 21.8 步。强制同样的剩余预算，成功数没有改变。')
    d.h('转向改变了输入的作用，平移的额外效果还不确定')
    d.para('H 对 C 的优势从 t 到 u 增加 54.0 个百分点，到 h 增加 68.3 个百分点。按楼整体翻转，两个检验经 Holm 校正后 p 均为 0.0039。h 相对 u 额外增加 14.3 个百分点，区间为 -1.7 至 +29.2，无法说明两者等效。',size=10.45,gap=6)
    d.note('冷启、重复和真实图像要分开比较',
       '从 t 到 h 增加的 43 次净成功差中，R 相对 C 变化 32 次，H 相对 R 变化 11 次。后一项按四个补充分解一起校正后 p=0.0625。这个等式不能证明 32 次变化都有相同原因。',warn=True)


def stopping(d):
    q=read(run('49')/'distance.json')['followup']
    a,b=q['near'],q['moving']
    assert (a['win'],a['loss'],b['win'],b['loss'])==(30,1,11,7)
    d.page('真实历史和重复图   /   实验 37、49','什么时候非得看到较早的画面',
       '把交还后的观察槽固定为八个。相机、指令、会话重启方式和交还预算都相同，只有槽里的图不同。先看交还时已经可以成功停止的 43 条，再看其余 63 条。')
    d.figure('stop_repeat')
    d.caption('图 15    左图是交还后前 32 个动作里已经正确停下的条数。右侧按完整预算统计，行是真实历史的成败，列是重复图的成败。两个颜色各表示一种输入独自成功。')
    cells=[]
    for v,tag in [(a,'已在 3 m 内'),(b,'仍需前进')]:
        cells.append([tag]+[pair(v[k]) for k in ('native','cold','method','base')])
    d.table(['回线时','原版','冷启','偏离前八槽','重复当前图'],cells,
             widths=[1.01,1.77,1.77,1.77,1.77],fontsize=8.25,row=21,gap=7,highlight=(0,))
    d.caption('表中依次为成功数 / 分母、成功率、含失败 SPL。动作以偏离前观察为截止，不包含纠偏过程。第 26 项用更晚的截止点，两组分数不应混用。')
    d.h('真实画面帮助专家留在已经到达的地方')
    d.para('近区真实历史救 30 损 1，按楼 p=0.002。它在 16 步内已有 35 次正确停止，重复图仅 3 次。前者曾走出目标区 5 次，后者 34 次。远区救 11 损 7，按楼 p=0.469。',size=10.5,gap=6)
    d.para('11 栋楼都含两类任务。逐楼计算真实历史对重复图的优势，再把近区减远区，等楼权平均为 +64.9 个百分点，重抽区间为 +37.2 到 +98.7。这是事后比较，两组任务的难度也可能不同。',size=10.5,gap=5)
    d.note('能够停止和知道下一段往哪走是两道问题',
       '近区只有一次交还后立即正确停止，绝大多数仍需若干动作。真实历史相对重复图的收益和停步时机都值得保留，不能据此声称专家已经准确定位剩余的语言指令。')
