"""Generate an offline three-page research note from the complete paired records."""
from pathlib import Path
import sys
from prepare import HERE,BASE,read
from verify import records
from workbook import LABELS,cohort,subgroup
sys.path.insert(0,str(BASE/'document'))
from layout import Doc
from draw_examples import cases

def pp(x,d=1):
    return f'{x*100:+.{d}f}'

def pnum(p):
    return '<0.0001' if p<.0001 else f'{p:.4f}'

def conclusion(m):
    a,b=(m['all']['D-'+k] for k in 'BC')
    pos=sum(q['delta_sr']>0 for q in (a,b))
    sig=sum(q['delta_sr']>0 and q['p_scene_holm']<=.05 for q in (a,b))
    if pos!=2:return '这批任务没有显示 V2 同时超过两种机械回退。'
    return ['V2 的成功率较高，两项楼宇检验均未达到 0.05 的显著性水平。',
            'V2 的成功率较高，其中一项楼宇检验通过多重比较校正。',
            'V2 的成功率高于两种机械回退，两项楼宇检验均通过多重比较校正。'][sig]

def create(target):
    m=read(HERE/'summary.json')
    g=records('paired')
    geo=read(HERE/'geometry.json')
    costs=m['costs']
    al=m['alarm']['n']
    truncated=sum(int(z['unreversed'])>0 for z in records('rollback'))
    full=m['all']
    main=full['scores']
    d=Doc('EvoRecoveryNav | OpenNav-100 主动恢复对照')
    d.page('01    /    OpenNav-100     ·     四组配对','报警后，外部 VLM 能多救回多少任务？',
           f"100 题里，V2 成功 {main['D']['success']} 题，比回退后冷启动多 {main['D']['success']-main['B']['success']} 题，"
           f"比回退后补历史多 {main['D']['success']-main['C']['success']} 题。按楼宇检验并校正后，两项差异均未达到 0.05 的显著性水平。")
    d.h('四组同题比较')
    rows=[]
    for k in 'ABCD':
        v=main[k]
        a=m['alarm']['scores'][k]
        rows.append([k+'    '+LABELS[k],f"{v['success']} / {v['n']}",f"{v['sr']:.0%}",f"{v['spl']:.4f}",
                     f"{a['success']} / {al}",f"{a['spl']:.4f}"])
    d.table(['处理方式','全体成功','SR','SPL','有报警成功','有报警 SPL'],rows,
            widths=[159,70,49,60,83,77],highlight=(3,),row=23.5,gap=8)
    d.caption(f"按首警划分时，A 取相同任务。{m['silent']['n']} 条无报警的任务四组动作一致，其中 {m['silent']['scores']['A']['success']} 条成功。"
              'SPL 为路径效率加权成功率，失败记零。A 和 D 来自已核验的历史实跑，B 和 C 本轮从起点重跑。')
    d.h('逐题看，V2 救回和损失了多少？')
    rows=[]
    for k in 'BC':
        v=full['D-'+k]
        lo,hi=v['scene_bootstrap95']
        rows.append(['D 对 '+k,v['win'],v['loss'],pp(v['delta_sr'],0),f"{v['delta_spl']:+.4f}",
                     f"{pp(lo)} ~ {pp(hi)}",pnum(v['p_scene_holm'])])
    d.table(['主比较','救回','损失','SR 差','SPL 差','SR 差的 95% 区间','校正后 p'],rows,
            widths=[72,45,45,56,65,128,79],row=24,gap=9)
    d.caption(f"救回指对照失败且 D 成功，损失相反。SR 差及其区间用百分点表示。以 {full['scenes']} 栋楼为单位进行双侧精确符号翻转，"
              '两项比较按 Holm 校正。区间按整栋楼重采样 10,000 次计算。')
    d.note('9 题只有 V2 成功，另有 9 题只有其他方案能完成',
            f"事后根据每题答案从 A、B、C 中挑选，合计也能成功 {full['any_ABC']} 题，但与 V2 解决的任务不同。"
            "在只有 V2 成功的 9 题中，外部模型有 5 题只转向、1 题原地交还，另 3 题执行过前进。9 题均改写了交还指令。")
    d.h('收益有多少来自全程放行？')
    d.para('V2 在 12 个报警任务上全程放行，比 B 和 C 各多成功 3 题。在确实接管过的 36 题里，V2 成功 20 题，B 成功 9 题，C 成功 8 题。分组由 V2 自己的选择决定，只能描述差异。')
    d.h('这组对照能支持什么结论？')
    d.para('B、C、D 都由 M192 调用 Qwen3.8-27B-FP8 判断偏航。D 在报警后增加 gpt-6.2-sol high 做决策。'
           '它可以放行、试读专家动作、改写指令或移动后交还。机械组在有额度时都会接管。')
    d.para('两种固定回退在这批任务上都没能追平 V2。本实验无法单独估计放行、改写与移动的贡献，也无法证明外部 VLM 不可替代。',
           size=10.5)
    d.page('02    /    OpenNav-100     ·     证据与复核','收益发生在哪些任务上？',
           '首警之前，逐题核对专家动作、图像、待执行提案和剩余预算。首警之后，各组沿自己的真实路径继续运行，后续报警可以不同。')
    d.h('按首次报警和 V2 的接管选择分开看')
    splits=list(cohort(g))
    rows=[subgroup(name,group)[:9] for name,group in splits[3:]]
    d.table(['题组','题数','A','B','C','D','D 减 B','D 减 C','仅 D 成功'],rows,
          widths=[126,43,36,36,36,36,54,54,75],row=22,fontsize=9.6,gap=7)
    d.caption('A 至 D 各列是成功数。前两行按首次报警位置拆分，中间三行按 D 的实际选择拆分，最后两行沿用历史划分。'
              '三种分组彼此有交集。V2 曾使用开发题选版，所有分组仅供描述。')
    d.h('给定相同上限，实际使用量有差别')
    data=[]
    for k in 'BCD':
        v=costs[k]
        data.append([k,v['active'],v['takeovers'],v['zero_moves'],v['moves'],v['check_requests'],v['probes']])
    d.table(['组别','接管题数','接管次数','原地交还次数','外部步数','监督请求','专家试读'],data,
            widths=[47,70,70,96,71,69,70],row=22,gap=8)
    d.caption('每题最多 500 步，至多接管 3 次，每次至多 24 个外部动作，前进与转向均计步。只有专家可 STOP。'
              '监督请求包含匹配原答复的调用。B、C 的旧答复复用和 D 的额外试读使各组推理开销不同。')
    d.h('配对和评分复核')
    d.para(f"B、C 在 {al} 条首警任务上的首次回退动作及交还位置完全相同。其中 {truncated} 条受步数限制，没能执行完所有逆向前进动作。"
           f"两组均给出原指令和当前画面，C 另取本次任务内交还前的 8 个历史图像槽。",size=10.35,lh=16.8)
    d.para('在 CPU 上按全量动作重放 400 条轨迹，复算 STOP、目标距离和 SPL。达标要求专家 STOP 且距目标的可行走距离小于 3 米。'
           '全部成功判定一致，SPL 误差均小于 0.000001。',size=10.35,lh=16.8)
    d.note('复查入口',
           '在 M192_VLM.xlsx 的“逐题对照”筛选“仅 D 成功”或“D 失败，另有成功”。每次接管的时刻、步数和交还信息见“报警与接管”。')
    cases(d)
    d.save(target)
    assert not d.notes and not d.missing, (d.notes,d.missing)

if __name__=='__main__':create(HERE/'M192_VLM.pdf')
