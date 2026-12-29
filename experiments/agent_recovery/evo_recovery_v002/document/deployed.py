"""The same 100 starts, then the post-return subgroup. No subset replaces the deployment estimate."""
from layout import *
from mechanism import pair
from angle_test import STAGES

GROUP={'r2r':'保留 R2R','open':'OpenNav','rxr':'RxR 英语'}
ANALYSIS=BASE/'analysis'

def pctp(x):
    if x==1:return '1'
    if x<.001:return '<0.001'
    return f'{x:.4f}'.rstrip('0')

def deployment(d):
    scored=read(run('55')/'summary.json')
    groups={k:scored[k]['all'] for k in STAGES}
    n=sum(len(s['mismatched']) for s in scored.values())
    assert all(a['n']==100 and a['differing']['manual']==0 for a in groups.values())
    d.page('八个计数的整程验证   /   实验 55','实际报警后，选择历史能多完成几题？',
      '同一冻结专家、监控器与动作预算，从三个集合的起点出发。只在首次报警时介入，不能反走就原地重开。有反走时固定 90° 方位约束，再依据训练表选择给不给交还前的八幅图。')
    methods=[('native','原生 A'),('clear','原地重启 D'),('original','反走后冷启 C'),('history','反走后历史 H'),
             ('repeat','反走后重复 R'),('live','按转角决定 L')]
    d.table(['交还方式',*GROUP.values()],[[title]+[pair(groups[g]['scores'][key]) for g in STAGES]
         for key,title in methods],widths=[1.05,1.6,1.6,1.6],fontsize=9.2,row=20.5,highlight=(5,),gap=7)
    d.caption('每格为成功数、SR、含失败平均 SPL。主检验为保留 R2R 上 L 对 A、C、H、R 和手写规则。五项按楼双侧翻转并作 Holm 校正，p 依次为 '+
          '、'.join(pctp(groups['r2r']['primary'][k]['p_scene_holm']) for k in ('native','original','history','repeat','manual'))+'。')
    d.figure('pipeline')
    d.caption('固定顺序比较 A、D、C 和 L。横轴为成功率之差，单位为百分点，线段为重抽建筑的 95% 区间。每行右侧为救回和损失数。前三行相加为总变化。不同顺序可有不同分解。')
    d.h('改变整条轨迹和改变交还输入是两笔账')
    def net(key):
        return '、'.join(str(groups[g]['primary'][key]['win'])+' 救 '+str(groups[g]['primary'][key]['loss'])+' 损' for g in STAGES)
    d.para('依表头顺序，L 相对原生分别为 '+net('native')+'。只改输入，即 L 相对反走后冷启，分别为 '+net('original')+'。',size=10.3,lh=16.4,gap=6)
    d.note('哪些量真正来自经验',
        '三组共 300 题，训练表选择均与手写 45° 规则一致。原生与原地重启取自实验 36，和本轮的前缀及回退核对有 '+str(n)+' 题未全匹配。其余输入共用本次交还。RxR 的 5 个不连通任务仍按失败计入主成绩。',warn=True)


def beyond(d):
    src=read(ANALYSIS/'beyond.json')
    d.page('从回线到接续   /   实验 55','专家是在继续，还是只把退掉的路走回来？',
      '交还后向前走一米，可能还没有赶上之前已经到过的位置。这里一直记到交还时刻，把原轨迹和外部纠偏在参考线一米内走到的最远进度当作基准。该信息只在终局后计算。')
    d.table(['起点组','连通','报警','反走','线外反走','回到线上','还需接续'],
       [[GROUP[g],100-src[g]['disconnected']]+[src[g][x] for x in ('alarm','physical','alarm_off','returned','eligible')] for g in STAGES],
       widths=[1.4,1,1,1,1.25,1.25,1.2],highlight=(1,),row=23,gap=8)
    d.caption('从左到右逐步筛选。线外指报警处距参考折线超过 1 米，线上指交还处在 1 米内。最后一列还要求交还处距终点至少 3 米。该表只讨论可连通情形。')
    d.h('同一交还位置，16 步内能否进入新路段')
    vals=[]
    for g in STAGES:
        s=src[g]
        for k,title in [('C','冷启'),('H','历史'),('R','重复'),('L','实际选择')]:
            v=s['selected'] if k=='L' else s['stats'][k]
            n=v['n']
            assert n==s['eligible'] and n>0 and v['local16']>=v['new16']
            vals.append([GROUP[g] if k=='C' else '',title,n,v['local16'],v['new16'],v['new32'],
                v['new16_table']['progress1_success1'],v['score']['success']])
    d.table(['组别','输入','题数','从 h +1','新 16','新 32','新 16 且成功','终局成功'],
         vals,widths=[1.3,1.2,.8,1,.8,.8,1.45,1.2],highlight=(3,7,11),fontsize=9.1,row=19.4,gap=8)
    d.caption('从 h +1 要求 16 步内超过交还处参考进度至少 1 米。新进度改用交还前最远处，加 1 米后再要求距线不超过 1 米。通过停止获得成功不自动算推进。按题计，L 从 C 与 H 中选择。')
    d.h('用独立标注的下一段末端再核对一次')
    def hit(g):
        v=src[g]['selected']
        return f"{GROUP[g]} 有 {v['markers']} 题可查，{v['mark32']} 题到达，其中到达终段 {v['last_hits']} 题"
    d.para('取此前从未接近、且比已知进度远一米以上的首个 FG-R2R 分段末端，判定交还后 32 步内是否实际进入一米范围。'+hit('r2r')+'。'+hit('open')+'。RxR 无此配套标注。',size=10.25,lh=16.6,gap=7)
    d.note('进度标签不等于对模型内部状态的测量',
      '交叉或折返会使最近投影跳变。只看走得更远会遗漏在终点半径内及时停下的任务，只看最后成功也会漏掉中间再次走错的过程。逐题回放同时展示三维离线距离、动作和最终得分。')
