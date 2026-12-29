"""The directional and linguistic follow-ups to the physical handoff evidence."""
from layout import *
import evidence


def metric(r):
    return f"{r['success']}/{r['n']}  ({r['sr']:.1%})"


def pair(r):
    return f"{r['success']}/{r['n']}   {r['sr']:.1%}   {r['spl']:.4f}"


def direction(d):
    v=read(run('10b')/'summary.json')['moving']
    assert v['native']['success']==9 and v['n']==41
    d.page('机制检验   /   朝向与位置','仅在原地转向，历史就从负增益变为正增益',
      '把每一次真实偏航保留下来。在同一处超过路线一米的位置，先只改变朝向，再与沿参考路线实走后的结果配对。两次交还都用相同的英文全文和偏航以前的八个图像槽位。')
    d.figure('interaction')
    d.caption('图 3    同一批 41 条、8 个建筑，按模拟器原始动作计费。转向组平均 7.15 步，实走组平均 20.05 步，两组独立从同一个偏航点出发。引导它们的方向来自参考路径。')
    rows=[]
    for phase,label in (('off','不移动'),('heading','原地转向'),('restored','实走回线')):
        rows.append([label]+[pair(v[phase+'_'+a]) for a in ('original','prefix','repeat')])
    d.table(['交还位置','原文冷启动','固定偏航前历史','重复当前画面'],rows,
        widths=[.9,1.91,1.91,1.91],highlight=(1,),fontsize=9.2,row=21)
    d.caption('每格为成功数 / 总数、SR、平均 SPL。相同题目和 seed 下，原版 9/41（22.0%，0.1626）。图 2 的 32/41 允许使用纠偏画面。此处固定在偏航以前，因而实走组为 28/41。')
    d.h('这条证据改变了什么')
    d.para('先按题计算接入前缀与冷启动的差，再比较物理状态。原地转向相对不动，交互为 +34.1 个百分点。实走回线对仅转向为负 2.4 个百分点。两种参考方向相同，当前图像与剩余步数仍可能不同。')
    d.para('偏航点直接冷启时仅 5/41 次先前进，给前缀变为 37/41。重复画面也达到 36/41。专家对接口的反应可能会巩固原有方向。只有将接管前后的方向、文字与视觉条件分开，才能检验其机制。',gap=4)
    d.caption('数据来自 10b。主交互按建筑翻转 p=0.094。直接比较转向与不动的 21 救 3 损为补充分析。结果不证明平移无效。')


def language(d):
    x=read(run('04')/'summary.json')
    z=read(run('19')/'crossed.json')['all']['usable']
    assert x['all']['n']==109 and z['n']==218
    d.page('机制检验   /   语言进度','同样两段原文，换一个交还位置会怎样',
       '裁短指令会同时改变语义和长度。在每条路线上挑两个仍需继续的位置，把人类标注的两段剩余原文交换。匹配和错配都含完全相同的两段文字，区别在于哪一段在哪个位置出现。')
    d.figure('crossed')
    d.caption('图 4    109 条不同路线、218 个实际位置。每个位置都重新开始会话，使用当下观察和同一套原生传感器。使用参考位置和 FG-R2R 标注，无自然偏航前提，所估计的是受控条件下的语言效应。')
    q=[]
    for a,name in (('original','完整原文'),('matched','对应位置的剩余原文'),('swapped','两个位置互换')):
        r=z[a]
        q.append([name,metric(r),f"{r['spl']:.4f}",f"{r['hit32']}/{r['n']}"])
    d.table(['交给专家的文字','最终成功率','平均 SPL','32 步局部到达'],q,widths=[2.,1.7,1.,1.4],row=22,highlight=(1,))
    d.caption('每个任务先把两个位置的差值合并，再按 109 条路线翻转。匹配相对错配 45 条更好、15 条更差、49 条持平，双侧 p=0.00067。按 10 个建筑翻转 p=0.0039。原版在这 109 题为 58/109（53.2%，0.4721）。')
    d.h('哪些结论能进入正文')
    d.para('早段给全文成功 61 次，给正确后缀为 55 次。晚段全文只有 28 次，正确后缀为 50 次。内容和所在位置的组合确实会影响接续。把指令一律截短仍可能损失早期参照。')
    d.note('交还时还要自己定位词位',
       'OpenNav 子组只有 25 条，匹配优势为 6 个百分点，p=0.683。要在真实恢复后自行读出正确词位，见实验 26。这里没有观察到专家内部的进度表征。',True)


if __name__=='__main__':
    d=Doc()
    for f in [evidence.case,evidence.literature,evidence.neighbors,evidence.history,direction,language]:f(d)
    d.save(WORK/'mechanism.pdf')
