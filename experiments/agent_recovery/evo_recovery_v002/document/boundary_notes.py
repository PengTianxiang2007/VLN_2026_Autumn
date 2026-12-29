"""One learned split on an independent training stream. Paper boundary != online 90 degree setting."""
from layout import *
from mechanism import pair
from deployed import pctp,ANALYSIS


def training(d):
    s=read(run('60')/'summary.json')
    vals=read(ANALYSIS/'boundary_uncertainty.json')
    q=vals['selected']
    assert vals['n']==s['all']['native']['n']==234 and vals['null_draws']==99999
    d.page('只看一次终局的学习   /   实验 60','不告诉恢复器 45°，它会把界线画在哪里？',
       '把反走的最后一次前进之后的净转角分成 13 个取值，不指定界线和方向。按角度从小到大，最多换一次输入。连同始终冷启和始终给历史，一共 26 条规则。')
    d.para('使用另一批 1,536 条训练路线。234 次受控回线后每次只实走一个输入。第一批等概率抽签，以后以三分之二的概率执行当前偏好。一次反馈只改一个整数，历史成功或冷启失败给正数，另两种为负数。绝对值等于 2 除以实际输入被抽中的概率。',size=10.4,lh=16.6,gap=6)
    d.figure('boundary',maxheight=192)
    d.caption('横向为 13 个角度。每行给出累计分数，绿色是新发布规则给历史的角度。每次都选让绿色各格合计分数最大的规则。平手时先选历史格更少的，再按 0 表示冷启、1 表示历史的字典序取最小。')
    stages=s['blocks']+[s['all']]
    d.table(['收集批次','原生','实际抽中的输入','冷启次数','给历史次数'],
       [[str(i+1) if i<4 else '合计',pair(b['native']),pair(b['chosen']),b['allocation'].get('original',0),b['allocation'].get('history',0)]
         for i,b in enumerate(stages)],widths=[.92,1.98,1.98,.87,1.03],fontsize=9.2,row=19.6,highlight=(4,),gap=7)
    d.caption('表内为成功数、SR 和平均 SPL。实走同时包含有参考辅助的纠偏与随机探索。不能从这两列读出发布规则带来的增益。')
    d.h('选出最高分这一步会放大随机起伏')
    d.para(f"假设每条训练题都不受输入影响，固定已经看到的终局，重新抽签并重学四批。在 99,999 次模拟中，最高分超过较好恒定输入的幅度达到观测值 {vals['stat']} 分或以上的次数为 {vals['ge']:,}，单侧 p 为 {vals['p']:.5f}。这是一个较强的逐题零假设。",size=10.25,lh=16.4,gap=6)
    if q['incompatible']:line='概率区间与可能范围不相交，应核查随机化假设。'
    else:line=f"同时考虑 25 个非手写候选和未看到的另一种终局，训练集相对手写的净成功数 95% 界为 [{q['low']:.1f}, {q['high']:.1f}]。"
    d.note('最终选择在 '+str(q['support'])+' 条训练题上与手写方案不同',line+'这个范围针对固定训练集，外测必须另算。',warn=True)


def transfer(d):
    bank=read(run('60')/'decisions.json')
    info={}
    for n in (52,53,54,55):info.update(read(run('60')/f'transfer{n}.json')['groups'])
    labels={'52/r2r':'保留 R2R','52/rxr':'RxR 英语','53/middle':'中间角','54/ends':'ASENA 两端','54/middle':'ASENA 中间角',
            '55/r2r':'保留 R2R','55/open':'OpenNav','55/rxr':'RxR 英语'}
    d.page('从受控纠偏到真实接管   /   实验 60','学来的分界超过手写规则了吗？',
       '在已经执行的相同输入条件中，分别取第一次发布、合并为一个角度组、手写 45°、最后一次发布指定的终局。所有外测组共用同一条已封存的最后规则。这些是配对重算。')
    def cell(v):return f"{v['success']}/{v['n']}  {v['spl']:.4f}"
    for views,title in [(2,'有参考辅助的回归，一道题两个朝向'),(1,'从头出发，每道题只有一个实际朝向')]:
        d.h(title)
        vals=[]
        for key,name in labels.items():
            v=info[key]
            if v['views']!=views:continue
            items=[cell(v['scores'][k]) for k in ('first','pool','manual','final')]
            z=v['vs']['manual']
            vals.append([name,*items,z['changed'],f"{z['win']} / {z['loss']}"])
        d.table(['组别','第一轮','合并','手写','第四轮','改选','救 / 损'],vals,
           widths=[1.46,1.46,1.46,1.46,1.46,.61,.78],fontsize=8.8,row=22,highlight=(0,1) if views==2 else (),gap=7)
        d.caption('每格为成功数和平均 SPL。改选、救回与损失均比较第四轮与手写。'+
            ('上两行为预先指定的外测。以题内两个视角的平均作比较，再按楼重抽或翻转。' if views==2 else
             '未反走的题保持原有决定。训练时取图截止于最后六步转向之前，实走使用真正交还时刻。'))
    d.h('预设的两项外测')
    for key in ('52/r2r','52/rxr'):
        m=info[key]['main']
        a,b=m['scene_bootstrap95']
        d.para(labels[key]+f" 相对手写的 SR 差为 {100*m['delta_sr']:+.2f} 个百分点，按楼重抽的 95% 区间 [{100*a:+.2f}, {100*b:+.2f}]，两项 Holm 校正后 p 为 "+pctp(m['p_scene_holm'])+'。',size=10.3,lh=16.6,gap=5)
    def code(k):return ' '.join('H' if v=='history' else 'C' for v in bank['choices'][k])
    d.note('每 15° 一个选择，从 0° 读到 180°',
        '第一轮 '+code(1)+'。第四轮 '+code(4)+'。H 给八个历史槽，C 只看当前观察。手写为前四格 H、其余各格 C。')
