VARIANTS = {"T": """请建立本段的空间记忆 forks。找出本段最清楚的路线选择点，包括机器人没走的那条路。逐帧看路面在哪里分开：一条延伸向前，另一条通往侧面；两个入口分别通往不同地方；固定结构两侧各有通路。特别注意只在开始或末尾能看到的去路。只要能看到两条独立可行的路线，即使选择未知也记下来。若所指的两条路只是同一通道的两边、隔着关门或只是转身前后的单一路线，这一处不要写。
每个新分岔用一个对象，旧分岔不要重新编号。at 取能同时看清两支的已展示帧，exits 用简短英文写各自方向与可见地标。choice=0 和 via=0 是有效记录。只有看见已经通过入口、或直行走过旁边的入口时才更新两个值：choice 是实际走的那一支在 exits 中从 1 起的编号，via 是足以证明已通过的后一个展示帧。没有充足证据不要猜所走方向。"""}

def edit(system, kind, variant):
    if kind not in ('initial', 'segment'):
        return system
    start, after = (('Look specifically for actual choices in this interval:', 'Prior notes can be wrong.')
                    if kind == 'initial' else ('Record actual junctions or choices of entrances in forks.', 'proof holds the ordered frame IDs'))
    assert system.count(start) == system.count(after) == 1
    i, j = system.index(start), system.index(after)
    assert i < j and system[j-1] == '\n'
    return system[:i] + VARIANTS[variant] + '\n' + system[j:]
