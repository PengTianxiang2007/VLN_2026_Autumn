"""Three fixed cohorts. The first was the primary test of the physical rule."""
from layout import *
from mechanism import pair

STAGES=['r2r','open','rxr']


def angle_test(d):
    q=read(run('36')/'summary.json')
    p=read(BASE/'analysis/opportunity36.json')
    for s in STAGES:
        assert q[s]['angle']==60 and q[s]['all']['live']['n']==100
        assert p[s]['n']==100
    d.page('新建筑的整程评测   /   实验 36、56','绕开原来的报警点，专家就能走完吗',
      '训练时只从专家接回控制后的前 32 步动作更新角度，固定在第四批发布的 60°。没有可行反走时原地重开，不报警则维持原版。三组各 100 题，所有建筑都在训练集之外。')
    methods=[('native','原版'),('clear','原地重开'),('initial','初始 0°'),('ninety','固定 90°'),
             ('arrival','抵达即交还'),('live','学得 60°')]
    d.table(['策略','保留 R2R','OpenNav','RxR 英语'],
        [[label]+[pair(q[g]['all'][k]) for g in STAGES] for k,label in methods],
        widths=[.97,1.56,1.56,1.56],fontsize=9.3,row=20.5,highlight=(5,),gap=7)
    d.caption('每格为成功数、SR 与含失败的 SPL。R2R 上对原版、初始、固定 90° 和抵达即交还的四项楼级双侧检验，Holm 校正后 p 分别为 1、1、1、0.25。额外收集早期角度的反馈后，300 题的动作计划完全相同。')
    d.figure('opportunities')
    d.caption('图 20    左侧把原版未成功的题分成未报警、报警却无一干预可解、原地重启可解和只有反走方案可解。右侧是实际学得方案相对原版的救回、损失与净变化。绿色需要事后对照才能判断。')
    d.h('复访减少，部分得失抵消')
    d.para('在 OpenNav 的 32 次反走上，学得角度让 32 步内回到报警点附近的次数从 9 降到 3。减少的六次里一救、一损、四次终局不变。R2R 的 22 次反走从 7 降到 3，少掉的四次也只是一救、一损。',size=10.3,lh=16.4,gap=6)
    d.note('端点不连通的五条 RxR 仍在整组成绩中',
       '原生引擎的失败 SPL 在起终点不可达时为非数，按零分报告。只看其余 95 条，原版 45/95（47.4%，0.3852），学得角度 51/95（53.7%，0.4000）。14 次回线且仍需接续的轨迹都在连通组。',warn=True)
