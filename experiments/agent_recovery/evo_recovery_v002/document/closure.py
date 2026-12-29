"""Return-time comparisons reuse the first actual alarm and keep zero-intervention tasks."""
import csv
from layout import *
from mechanism import pair


def timing(d):
    recorded=read(run('31b')/'eval.json')
    cohorts=['open','transfer']
    assert all(not recorded[g]['mismatch'] for g in cohorts)
    d.page('在线消融   /   实验 31b、39','专家先找方向，指令跟着回退，值得吗',
       '两项消融分别检查交还时机与文字定位。复用此前到首次真实报警为止的前缀，在模拟器中真实执行交还与接续。先提交实际选择，再补全同题条件对照。')
    d.h('先冷启转向，再补入历史')
    d.para('MOON 报警后反走至最后一次前进。先给专家当前图和全文，执行开头至多 12 次连续旋转。遇到第一个非转向动作之前重开会话，给同样的全文和八个旧图槽。两次生成的转向前缀均与对应冷启一致。',size=10.3,lh=16.3,gap=7)
    methods=[('A','原生'),('D','报警原地冷启'),('B','抵达直接冷启'),('V','抵达补历史'),('R','先旋转再补历史')]
    d.table(['方案','OpenNav 的 100 题','迁移的 100 题'],
        [[s]+[pair(recorded[g]['all'][k]) for g in cohorts] for k,s in methods],widths=[1.55,1.87,1.87],row=20,highlight=(4,),gap=8)
    d.caption('OpenNav 和迁移组有 32 与 21 次可行反走。相对抵达即补历史，先转向分别多付 252、163 步，成功数分别少 2 题、多 4 题。两组的局部和全程检验均未在校正后达到 0.05。无可行反走时按各自的原地方案执行。')
    d.h('回到旧的画面时，把语言也恢复到旧位置')
    old=read(run('39')/'eval.json')
    groups=['open','paired_transfer']
    labels=[('native','原生'),('T','沿用报警处文字'),('S','回到锚点文字'),('F','保留全文')]
    with (run('39')/'eval.csv').open() as f:
        edited=[q for q in csv.DictReader(f) if q['cell']=='different']
    success=[q for q in edited if q['S']>q['T']]
    assert len(success)==6 and all(q['b_word']=='0' and q['F']==q['S'] for q in success)
    d.para('改用 MIA 的报警和语言定位。回到最早可行的正常锚点附近，固定锚点前的图像。只在报警时与锚点的预测后缀不同的任务中比较文字。下表第二组同时包含迁移与留出。',size=10.3,lh=16.3,gap=7)
    d.table(['同一交还点的文字','OpenNav 中的 14 题','额外 200 题中的 20 题'],
        [[s]+[pair(old[g]['different'][k]) for g in groups] for k,s in labels],widths=[1.55,1.87,1.87],row=20,highlight=(3,),gap=8)
    d.note('六个因改回锚点文字得救的任务，锚点文字都是全文',
        '额外 20 题中，锚点文字只在 4 题真正删掉前缀。20 题终局成败与给全文完全一样。相较报警文字，救 4 损 0，按楼校正 p=0.5。对已执行的分支检查 16 步推进，三种写法都只有 2 题。')
    d.caption('只在两时刻文字不同时介入，OpenNav 为 52/100（52%，0.4397），原生 52/100（52%，0.4558）。额外 200 题为 115/200（57.5%，0.5151），原生 119/200（59.5%，0.5419）。该策略共选 34 次接管，12 次确实回线且仍要继续。')
