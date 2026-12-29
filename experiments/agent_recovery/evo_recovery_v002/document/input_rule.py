"""Post-departure language test and the two decision rules trained on single returns."""
from layout import *
from mechanism import pair


def semantics(d):
    q=read(run('38')/'summary.json')['all']
    u=read(BASE/'analysis/late.json')
    assert q['n']==86 and q['prefix']['paired']['success']==80
    d.page('位置与文字   /   实验 38','已经偏航过一次，合适的后缀还管用吗',
      '从 406 条候选路线中找到 86 条。每条从相同的第一次偏航出发，可以在 64 个动作内分别走向两个有效边界。两个地点都还要继续走。九栋楼中有 57 条路线也参加了前面的文字交换实验。')
    d.figure('semantics')
    d.caption('图 17    绿色格把两段原文后缀放在各自对应的地点，蓝色格将它们交换。灰色格保留全文。右图统计每题两个位置合计增加或减少的成功次数。62 次历史组平局里有 4 次是一得一失。')
    cells=[]
    for grp,title in [('prefix','偏航前图像'),('original','仅当前图')]:
        v=q[grp]
        cells.append([title]+[pair(v[name]) for name in ('paired','swapped','full')])
    d.table(['交还输入','指令匹配','位置交换','保留全文'],cells,widths=[1.19,2.27,2.27,2.27],row=20.,fontsize=8.8,gap=8)
    d.caption('每格给成功数、SR 和含失败 SPL。每题实际走到两个地点，每个地点在六个输入下独立接续。共 1032 次，原版从起点成功 '+pair(q['native'])+'。配对检验先把同题两个地点取平均。')
    d.h('有历史时，匹配净多七次，下一里程碑只多一次')
    d.para('主比较下，15 题匹配更好，9 题交换更好，按楼双侧 p=0.188。32 步内达到下一标注目标的是 95 与 94 次。冷启动净多 18 次，按楼 p=0.031，属于次要比较。两种交还输入下的匹配效应直接相减，按题 p=0.280，按楼 p=0.047，未作多项校正。',size=10.35,gap=7)
    assert u['fixed_commands']['full']['p_scene_holm']==.046875
    d.note('阅读进度和决定裁剪是两个判断',
       '即使知道正确的文本边界，也不能假设每次裁剪都划算。给出偏航前图像和全文时成功 86 次，比配上人工后缀多 6 次。这组证据支持在主实验中把指令保持原样。')


def input_rule(d):
    q=read(run('42')/'summary.json')
    assert q['generations'][-1]['counts']['turned']['history']==[14,45]
    d.page('交还实现   /   实验 42','纠偏完成后，只在两种输入中选择',
      '纠偏结束时丢弃专家尚未执行的动作，取出原指令和交还帧。用实际执行的末段转向决定是否再补八个历史图像槽。更新只需要转角分组、当时的选择和这一题的成败。')
    d.figure('handoff_rule')
    d.caption('图 18    用真实案例 498 的动作解释两个角度。方向控制看回指报警点的夹角，输入选择看最后一次前进后的净转动。例子给出接口如何工作，不计算为新测试。')
    d.h('训练时每次只收一条真实接续')
    cells=[]
    for r in q['generations']:
        counts=r['counts']
        arms=['/'.join(map(str,counts[s][h])) for s in ('straight','turned') for h in ('original','history')]
        cells.append([str(r['generation']),str(r['observations'])]+arms+['历史 / 当前'])
    d.table(['批次','新接续','小角当前','小角历史','大角当前','大角历史','选择'],cells,
           widths=[.70,.77,1.11,1.11,1.11,1.11,1.3],row=19.4,fontsize=9.15,highlight=(3,),gap=6)
    d.caption('四列为累计成功数 / 已执行数。小角含 45°。两种选择各执行至少两次后，只有历史的（成功数 + 1）/（总数 + 2）更高才用它。每次换批时发布。这里的数据没有同题的另一种结局。')
    v=q['all']
    d.para('训练从 1536 条路线中选出 239 次还需前进的受控交还。参考助手执行纠正和等步数转向。同题原版为 '+pair(v['native'])+'，实际分配的输入为 '+pair(v['selected'])+'。两者相差了位置、朝向和交还，无法隔离学习的价值。',size=10.25,gap=6)
    d.note('直接手写的方案也给出完全相同的决定',
       '在末轮数据中删去任意一栋有贡献的训练楼，52 次复算都给出相同规则。它与预先写下的规则一致。即使外测优于始终使用当前图，也无法归功于继续更新这张表。',warn=True)


def reconsider(d):
    v=read(run('44')/'summary.json')['all']
    g=read(BASE/'analysis/leverage44.json')['all']
    z=read(BASE/'analysis/proposals44.json')['feasible']
    assert g['above']['n']==128 and z['first_change_equal_score']==81
    d.page('复判的代价   /   实验 44','换一个动作提案，警报能解除吗',
      '另一批 1536 条独立训练路线出现 191 次报警。原地重开会话，生成一份未执行的新提议。同一位判别器读取原来的图像和动作，只替换最后的提议。163 次存在可行反走，其中 141 次提议不同，可以重新评分。')
    d.figure('reconsider')
    d.caption('图 19    最近三次分数的平均值为 r。要使其降到 2.54 以内，最后的原始分数至少要下降 3 × (r - 2.54)。所需降幅中位数 0.755。虚线是这些样本里实测的最大降幅，不能当作模型的理论上限。')
    d.h('同一幅画面，模型能收到不同的提案吗')
    d.para('用部署时的模板、多模态处理器和实际动作重建输入。图像以同样张数与尺寸的占位图代替。141 对输入的 token 数一样，内容都变了。109 次连第一个动作也改了，其中 81 次原始分数完全相同。该检查无法区分模型依据和数值精度的影响。',size=10.35,gap=6)
    d.h('单次分数和完整报警决定并不相同')
    d.para('9 次新分数不超过门槛，但三次均值仍然超标。恰好只有任务 5889 的均值从 2.542 降至 2.500，撤回了警报，单次分数仍有 3.25。可行条件下，持续报警组原地重启 31/92，反走 20/70。解除组只有一次反走失败。',size=10.35,gap=6)
    d.para('同题原版 '+pair(v['native'])+'。含探索的实际训练方案 '+pair(v['live'])+'。救回 34 题，损失 64 题。另花了约 125 秒生成新提议，80 秒重评。',size=10.35,gap=6)
    d.note('把复判留在消融中',
      '所有四轮发布的两个格子都选原地重开。额外判别没有改变冻结的动作选择。这个实验不能排除更敏感的判别器或其他复判方式有用。',warn=True)
    z=read(run('45')/'summary.json')
    assert all(z[k]['matched_n']==100 and z[k]['all']['live']==z[k]['all']['clear'] for k in ('open','r2r','rxr'))
    d.caption('另 300 题从起点独立运行，全部与固定原地重开同轨。原版和复判成功数分别为 R2R 64 与 67、OpenNav 52 与 51、RxR 45 与 47，各 100 题。SPL 分别为 0.5484 与 0.5613、0.4558 与 0.4436、0.3659 与 0.3635。')
