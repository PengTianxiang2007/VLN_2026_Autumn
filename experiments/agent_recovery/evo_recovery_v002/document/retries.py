"""Matched retries on shared first-pass failures. The single-run study is separate."""
from layout import *
from mechanism import pair


def retry(d):
    raw=read(run('46')/'summary.json')
    labels={'open':'OpenNav','r2r':'保留 R2R'}
    groups=list(labels)
    scores={s:raw[s]['retry2']['all'] for s in groups}
    d.page('等预算的重试   /   实验 46','再给一次机会，更新经验多救了几题？',
        '受 RecurNav 的配对重试启发。两个集合从零独立开始。先用相同的 0° 策略跑完每一题。所有首次失败都安排两次重试，更新与冻结用同一份名单、同样的行动预算。')
    options=[('original','对照，原生单程'),('pass0','共同首次导航'),('initial','始终 0°'),('ninety','始终 90°'),
             ('arrival','抵达即交还 V'),('ninety_arrival','90° 后 V'),('arrival_ninety','V 后 90°'),
             ('frozen','只更新一次'),('live','连续更新两次')]
    d.table(['首次失败后怎么做','OpenNav','保留 R2R'],
       [[label,*[pair(scores[s][k]) for s in groups]] for k,label in options],
       widths=[1.27,1.81,1.81],row=20.5,highlight=(7,8),fontsize=9.6,gap=6)
    d.caption('首行是原版对照。第三行起均含共同首次导航，按最先成功的那次取 SPL，三次都失败记零。每个格子依次为成功数、累计 SR 与均值。两种固定轮换也由同一批真实的分支组成。')
    d.h('甄别第二次更新的独立作用')
    values=[]
    for s in groups:
        v=raw[s]
        checks=v['checks']
        comp=v['retry2']['contrasts']['frozen']
        assert checks['same_mask_primary'] and scores[s]['live']['tries']==scores[s]['frozen']['tries']
        beta=' → '.join(str(t['angle'])+'°' for t in v['updates'])
        values.append([labels[s],checks['f0'],checks['f1'],beta,checks['relevant_change'],
                    f"{comp['win']} / {comp['loss']}",f"{comp['p_scene_holm']:.3g}"])
    d.table(['组别','首败','再败','第一次 → 第二次','改动作','救 / 损','校正 p'],values,
         widths=[1.36,.76,.76,1.95,1,.94,.9],fontsize=9.1,row=21,gap=7)
    d.caption('第一次重试均用首批经验。再败是第一次重试仍未解决的任务，在这批任务里计改动作次数。比较继续更新与冻结第一次经验，按楼整组翻转，在两个集合间用 Holm 校正。')
    d.h('算进失败绕路的代价')
    def cost(s):
        r=scores[s]['live']
        return f"{labels[s]} 共 {r['tries']} 次导航，SPL 从 {r['spl']:.4f} 变成 {r['cost_spl']:.4f}"
    d.para('连续更新时，每题累加到首次成功或机会用尽为止，以走过的总距离重算路径效率。'+'。'.join(cost(s) for s in groups)+'。只为实验对照而在成功后继续执行的尝试另计。',size=10.4,lh=16.5,gap=5)
    d.note('这里能回答的是同一批失败题上的重试',
      '更新器只读交还后的动作，失败标签用于排定重试。每次最多 500 步。这个设计只借用了 RecurNav 的同预算对照思路，没有复现其子目标判断、经验蒸馏与工具。其他建筑上的单程能力要看单独的冻结测试。',warn=True)
