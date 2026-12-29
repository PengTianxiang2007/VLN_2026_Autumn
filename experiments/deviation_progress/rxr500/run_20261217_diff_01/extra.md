## 附录 A　底层数据结构与一致性条件

以下结构按语义组织。字段均沿用实现中的常见名字，省略部分中间缓存和工程字段。这里的伪结构用于理解与排查，不是可以直接传给命令行的 JSON Schema。对照单条记录时以实际文件为准。

```text
DifferenceBank（每条轨迹一个实例，沿用 NavigationBank 数据结构）
  instruction                      不可变的原指令
  budget                           初始导航动作总预算
  frames[t]                        起始帧及每个真实动作的事实记录
    frame, observation_ref         帧号和图像引用
    actor, executed, proposal_id    执行者、已执行动作、提案关联（可以为空）
    motion, motion_evidence        运动分类与相邻证据帧号
    pose_source, budget            rgb_only、本帧后剩余动作量
    stay_id, view_id               关键帧才有，普通过渡帧允许为空
  proposals[]                      未执行提案，离线主要是 STOP
  turns[]                          start, end, side, observed
  windows[]                        时间范围、原始读图、基础等级、锚点、活动项、地点
  places[P]                        局部地点，引用视图、地标提及、出口和位置依据
  physical_visits[V]               同一地点连续停留的时间段
    visit_id, place_id             到访编号、所属地点
    parent_visit, entry_view       上一次到访、此次进入的首个关键视图
    enter_heading, start, end      相对来向和已观察的关键帧边界
    location_evidence, views       位置依据、相关视图编号
  visits[Q]                        历史命名，这里 Q 是关键视图编号
    visit_id, stay_id, place_id    视图 Q、所属到访 V、地点 P
    parent_visit, frame, reason    前一视图、帧号、生成原因
    enter_heading, turn_ref        来向、关联转向结束帧
    candidates, evidence_frames    匹配候选、几何及移动依据
    landmark_instances, exits      地标提及索引与出口索引
  edges[]                          source, target, from_visit, to_visit, side, state, evidence
  mentions[]                       文字提及，含 label, place, visit, side, relation, observation_frames
  transitions[]                    可能的经过或穿越，关联候选通行边和窗口，不确证物体身份
  clauses[k]                       原文条件
    id, span, end_word             要求编号、原文片段、累计结束词数
    relation, prerequisites        关系集合与此前各项编号
    status, reference_visit        当前状态、证据参照视图编号
    support, contradict            支持与反证的帧号集合
  updates[]                        进度修订历史，含时间、要求编号、旧新状态、原因及证据
  anchor, progress_at              当前进度锚点与最近确认时间，重开时可不同
  events[]                         重访、歧义、受阻、存疑、报警等事件
  retrieved                        当前窗口最近一次读取的证据摘要
  decisions[]                      每窗最终判断，含帧号、证据索引及控制生效时间
  closed                           是否已经收到终止提案并关闭该条监督流
```

**编号陷阱。** 在 `physical_visits` 中 `visit_id` 表示到访 V。在底层 `visits` 中 `visit_id` 表示视图 Q，`stay_id` 才是 V。边的 `from_visit/to_visit` 和要求的 `reference_visit` 也沿用关键视图编号。`place_id` 是地点 P。不要拿 Q 的增量当到访次数，或拿地点数当经过的房间数。

**实体和拓扑的限制。** `landmark_instances` 这个字段名不能保证实例身份已验证。文字提及来自窗口描述，`instance_verified=False`。同一描述连续出现可能标记为重复读图。方向和关系来自文本与局部观察，不能据此断言同一张桌子、同一扇门。观察描述中的“穿过”即使有通行边和估计前移支持，最多形成候选转换。它不会直接把某一条边绑定为“第二扇门”。

**四类边的生成细节。** 两次关键视图间只要有估计前移，生成通行边。没有估计前移时，至少两次前进且全部判静止才判受阻。其余有尝试但无确定前移的边记不确定。受阻与不确定边的目标可以为空。仅看到的入口从窗口文字提及单独登记。新版的逐帧运动分类没有 unknown 分支，单次静止尝试仍可能留下存疑边。

**关键帧与普通帧。** 每窗口保留起点和终点。对中间位置 i，若第 i 个动作和第 i+1 个动作恰好有一个为前进，就在 i 保留关键视图。左转直接改右转可以分成两个转向段，但不必产生新的“前进与转向切换”视图。相邻同方向转向合并，观察到的旋转标志按逻辑或累计。

**指令切分的实际能力。** 原始英文先依据句末标点、部分逗号和连接词加动作动词分段，正则标记 stop、pass、enter、turn、ordinal、reference、return，未匹配时为 travel。一项可以有多个标签。每段的前置集合为所有编号更小的片段。地标识别用有限英文词表和别名归一，如 doorway/entrance 归到 door，corridor 归到 hallway。会忽略部分含否定或“尚需完成”词的短句。示意例中的语义单元不保证与实际正则切分数量相同。当前实现不能声称适用于任意语言或通用指代消解。

**折返许可。** 全指令存在 return 类标签时，任务级 permits_return 为真。这个保守开关没有逐次推断当前回头是否就是原文要求的那一次。它会影响未要求重访、跨地点持续偏离等规则，不会把所有其他理由产生的报警一并关掉。

## 附录 B　逐窗状态机与因果边界

```python
# 表意伪代码。输入是一个专家录制。真实的前进与转向编号为 1、2、3。
# 末尾的 0 是待判的 STOP，既不新增图像，也不增加动作开销。
bank = DifferenceBank(original_instruction, total_action_budget)
s = 0
fwd_attempts = 0
first_alarm = None

for t in observed_frame_indices:                   # 从 0 起
    if t > 0:
        fwd_attempts += int(action_that_led_to_frame(t) == FORWARD)
    stop = current_proposal_is_stop(t)
    due = stop or fwd_attempts >= 5 or (
        t - s >= 12 and fwd_attempts >= 1
    ) or (t - s >= 18)
    if not due:
        continue

    # 所有输入选取的帧号均不超过 t。一个终帧最多一个窗口。
    w = read_movement_and_conditional_questions(s, t, stop)
    new_actions = actions[s:t]
    delta = last_forward_rgb_difference_or_none(s, t)
    for i in range(len(bank.frames), t + 1):
        bank.push(i, executed_or_start(i), gray(i),
                  descriptor_if_key_view(i), boundary=(i == t))
    x = base_monitor_advance(w, new_actions, delta)
    base_alarm, base_review = calibrated_base(x, expert)
    r = bank.review(w, x.base)
    r.update(base_and_alternate_scores(x))
    r.persistence = classify_continuity(previous_rows, r)
    r.info = bank.retrieve(r, actions[:t])
    alarm, reason = fixed_policy(r, expert)
    wide = alarm or base_review
    bank.record_decision(r, alarm, wide, reason, r.info.frames)
    if alarm and first_alarm is None:
        first_alarm = deep_copy(bank.handoff_context())
        if until_first:
            break
    if stop:
        break
    s, fwd_attempts = t, 0
```

- `actions[s:t]` 为 Python 半开区间，实际对应从第 s 帧走到第 t 帧的 t−s 个动作。图像包含起点和终点。第 0 帧只写一次，相邻窗口共享边界画面，不重复记入执行动作。
- 对无末尾 0 的提前截断录制，仅处理已达到常规条件的窗口。未满窗的尾部可能尚未写入最后导出的快照。不能将“没有输出”当作检查通过。
- 延迟补问可以取早先的图像，但只能从实际问到之后使用结果。不会重写前一个窗口的判定和首报帧。
- 代码中的 `queried=False` 表示没有启用 M9 式的额外记忆探针，不能据此推断本窗沒有调用 Qwen。请求明细需查 `requests.jsonl`。
- 在实际在线部署中，审查耗时可能跨越新动作。本版同步回放没有测量这种控制延迟。请求累计耗时、报警帧差和控制生效帧分别表示不同的量。

## 附录 C　Qwen 调用策略与记忆读取

### C.1 基础读图 movement

每个完成的窗口有一项基础读图任务。输入包含原指令、最近至多三个先前窗口的摘要（当时帧号、观察、下一步）、窗口起止帧、已执行动作串 F/L/R 和当前是否拟停。原生历史回答的英文内容在推理中保持不变。手册里的中文是解释。

选图依次保留第 0 帧、区间起点 s、终点 t。如果本窗有前进，再保留首次前进前一帧、首次前进后的帧、最后前进后的帧。按窗长的八等分位置补图，仍不足时从 s−1 起向前每隔 3 帧补充，直到最多八张或历史耗尽。去重后按时间排序。这个采样器与空间关键帧采样器相互独立。

| 输出字段 | 允许内容 | 后续用途 |
|---|---|---|
| `observed` | 可见运动、房间与物体的自然语言描述 | 进入历史摘要，提取地点提及与地标线索 |
| `next_requirement` | 模型猜测的下一步要求 | 进入历史摘要，供监控器判断要求是否反复出现。不会覆盖原指令 |
| `route` | ok / risk / wrong | 本窗有前进时初始值分别为 0 / 1 / 2。纯转向时初始路线强度为 0 |
| `stop` | met / short / elsewhere / unknown | 已满足 / 还差一点 / 位置不符 / 不明。仅当提出 STOP 才作终点判定，另有独立终点检查 |

初始运动等级非零时，向前查看最近两个窗口的初始运动等级。若前两窗之一也异常，且这几次异常中至少一次为强，当前路线等级可为 2，否则先记 1。拟停时额外问终点位置，arrived 和 unclear 初始记 0，outside 和 wrong_place 初始记 2。后续的条件检查仍能改变这些值。

### C.2 分段核对 segment_progress

这里的“检查间隔”不同于主窗口。每次主窗口都会读图，但只有符合条件的窗口再问分段进度。

1. 在这条提问路径上，拟停、当下初步路线等级已达 2、或已有历史窗口的路线等级达到 2 时跳过。这里看的是窗口内部的 route_level，和 M13-diff 最终的 alarm 字段不是同一个东西。
2. 从上一次分段检查（首次为 0）累计前进尝试。达到 10 次可以问。达到 5 次且满足“首次检查、距上次至少 15 个动作、上次分段有冲突”之一也可以问。
3. 选取 reader 认可的分段起点和当前末帧之间至多 8 个均匀位置。传原指令、已有完成前缀和帧区间，请求 `ON_ROUTE / OFF_ROUTE` 以及从原文开头逐词复制的已完成前缀。分段问题不负责判定停止。
4. 抽取小写字母数字词序，比对新前缀是否与原文开头一致且长度不退缩、不超过原文。有效 ON_ROUTE 可更新 reader 的分段采样起点。只有更长的有效前缀才推进 Bank 中的确认进度。要求级状态只更新完整覆盖的非停止项。
5. OFF_ROUTE 会触发当前要求争议。重复冲突时检查最近三个窗口在分段核对前的原始风险、能否从原文定位具体争议要求、是否已有未完成的有效前缀等。同源连续的偏离意见不等于多份独立证据。

三种“进度”的区别尤其重要。reader 的 `segment_start` 是后续分段取图起点。Bank 的 `anchor` 是已确认语义进度的依据帧。`active` 是第一个尚未确认的要求编号，若全部确认则回落到最后一项。有效但等长的前缀可以改变下一段取图起点而不推进确认项。重访重开也不意味着基础 reader 已被彻底重置。

### C.3 路线核对点与延迟查询

行进窗中维护独立的候选核对点列表。相对于上一个候选点（首次从 0 起），新增前进尝试至少 8 次，或动作间隔达到 18，才在当前检查窗末尾登记新的路线核对点。登记本身可以不产生额外请求。

- 当前基础疑点 b 大于 0 且未停滞时，按需对最近至多两个候选核对点补齐结果。已经评过的点直接复用，查询不足时也可能回查更早一项的轨迹分。
- `track` 评估沿途轨迹。如果本点轨迹分至少 −2，或有上一个候选且其轨迹分至少 0，再做 `exit` 核对。出口原始比较分在内部取负后存为 cross。没有出口结果时，在合成分里用 −6。
- 评估旧点时还原当时的动作前缀和“当时没有拟停”的上下文。图像截止帧和本次实际调用生效帧可能不同。
- ASENA 还启用 stop_trail。拟停窗口未停滞、位置在外或错误、全局分至少 −1，并且已有路线候选且离最近候选不超过 18 帧时，会尝试按前一行进窗的真实前缀补查。不能把这次补查回填成旧窗提前报警。
- 原有条件问答还覆盖趋势、事件回看、假设、顺序、局部区域、最终位置和差距等。具体任务是否触发由已有证据决定。不能把单条轨迹的提问顺序当作每窗固定清单。

### C.4 检索器究竟返回什么

对当前要求，从当前进度锚点起回看争议更新，提取首个冲突、争议窗口数及冲突后确认通行的证据帧数。向前扫描近期窗口时，若遇到锚点之前、活动要求变化、状态不再争议或基础疑点为零，立即停止。该连续段内的不同地点数为 distinct_places。字段 repeated_visits 实际计的是这段中的窗口数量，不等于访问不同物理地点的次数。

取图按优先级加入当前末帧、近期重访对应的旧新两帧、进度锚点、必要时此前目标词出现的帧、本次转向边界、首个争议、最近可能发生转换的窗口、上次提到当前要求的窗口等。拟停时还会尝试加入倒数第五次前进前的视角。若仍有空间，加入最近通行边的起点与初始图。剩余位置优先在关键视图中选时间距离已选帧最远的候选，再从普通帧补齐。去重，按时间升序，最多八张。早期窗口可少于八张。

每次问答的实际图片要查该请求的 ids。retrieved.frames 与 decisions.views 只能说明这次记录了哪些证据。将证据列表当作所有 Qwen 调用的统一图片输入，会得出错误的机制解释。

## 附录 D　把各层分数合成一次最终判定

下面给出固定版的规则摘要与可推演伪代码。以已经完成基础问答和历史分级的窗口作为输入。原始图像无法通过这些算式直接还原自然语言回答。比较分的正负和阈值取决于固定模型与问题，不能当作置信概率或空间距离。

### D.1 从基础分级 b 到行进报警

基础分级沿用已有 reader、窗口复核、v50 和 v58 的顺序。先取复核后的路线等级与停止等级的较大者。分段冲突连续累积，在没有新分段回答的窗口保持上次计数。非冲突的分段回答会重置计数。冲突至少三次且本轮冲突期间伴有初始运动风险，或冲突达到五次，行进等级可以提升至 2。仅累计三至四次且缺少其他支持时，至少为 1。单次弱疑点若最近两个原分级都为零，通常降为 0，满足“等待后仍前移”例外时可保留 1。

STOP 路径也会调整基础等级。例如终点被判 wrong_place，但近处检查是 here 或 ahead，基础读图为 short，最终复核未指出 wrong 或 unfinished 时，可能由强降至弱。面对多次分段冲突、读图又认为 elsewhere 且终点未判到达，可能反向升级。最终 b 与当前一项自然语言回答不可互换。

```text
b              = 基础疑点 0、1、2
S              = 当前连续的分段冲突计数
U              = 最近至多三个行进窗 initial 之和
dual           = (b == 2) AND (S >= 2 OR U >= 2)
segment        = (b == 2 AND S >= 2)
C              = segment AND 最近至多三个行进窗中至少两窗 b > 0
R              = 最近两次可用路线核对分的加权结果，缺失用 −9
fresh          = 最近一次轨迹核对的图像截止帧就是 t AND track >= 1
dispute        = 活动要求状态为 disputed
may_return     = 原指令允许折返
unexpected     = 最近 16 帧存在确认重访 AND NOT may_return
same_conflict  = b > 0 AND dispute AND S >= 2
crossed        = same_conflict AND 本窗估计前移 >= 2
                 AND 连续存疑段不同地点数 >= 2 AND 冲突后通行证据帧 >= 5
blocked_run    = 同一活动项、同一锚点且 b > 0 的争议连续至少 3 窗
                 AND b == 2 AND S >= 3
                 AND 最近两窗估计前移之和 == 0 AND 这两窗前进尝试 >= 6
```

实际判定按顺序返回第一个命中的正式理由。常规行进的 C 如上，停滞已在此之前处理。

```text
if stalled:
    alarm(local_stall)                                         # 包括拟停窗口
elif proposed_STOP:
    按 D.2 判断
elif expert == ASENA:
    if blocked_run:                       alarm(persistent_without_motion)
    elif crossed AND R >= 0 AND NOT may_return:
                                           alarm(continued_past_conflict)
    elif same_conflict AND unexpected:    alarm(unrequested_return)
    elif dual:                            alarm(route_evidence)
    else:                                 no_strict_alarm
elif expert == StreamVLN:
    if same_conflict AND unexpected:      alarm(conflicting_return)
    elif blocked_run AND C:               alarm(blocked_with_conflict)
    elif crossed AND NOT may_return AND 争议窗口数 >= 3
         AND 冲突后通行证据帧 >= 10 AND R >= 0 AND (fresh OR C):
                                           alarm(continuing_on_disputed_route)
    else:
        base = (dual AND R >= 0.5) OR (NOT dual AND b > 0 AND R >= 2.5)
        suppress = (S == 0 AND R < 1 AND NOT C)
        if base AND NOT suppress:         alarm(route_evidence)
        else:                             no_strict_alarm
```

StreamVLN 的基础式是等价展开。先看强联合票与路线核对是否达到候选条件，再看 R 加上联合票为真时的 +1，或为假时的 −1，是否达到 1.5。不要把 ASENA 的强联合票直接代入 StreamVLN。上面的“路线核对分为负”也不意味着一定放行，停滞和未要求重访等路径仍可能生效。

### D.2 拟停评分和两套专家规则

```text
G = 全局终点比较分
Z = 0.4 × G + 1.5 × (b − 1)
specific = final 属于 {wrong, unfinished} OR gap 属于 {substantial, incompatible}
outside  = position 属于 {outside, wrong_place}
here     = near == here
ahead    = near == ahead
guard    = here AND 当前出现目标词 AND NOT specific
           AND S == 0 AND NOT unexpected AND G < 2
```

辅助的“未完成”判断在 b 为 2、最终复核为 wrong 或 unfinished、近处判断不是 unclear 且 G 至少 −3 时可直接支持质疑，否则回到 Z。“待完成”判断还查看最近两个行进窗口的历史检查分。如果最后一次至少 1.5，或两次均至少 1，并且 b 至少 1、G 至少 −1，也可直接支持质疑。没有可用提示的历史槽使用 −10。每次历史提示来自当时的 R、联合票及是否有疑点与停滞。

**ASENA。** 阶段判断按 A 仍沿正确路线且尚远、B 到达或接近目标、C 走错或被困、D 错过要求或目标后继续离开四类取受限输出。记对应的对数概率为 a、b_stage、c、d。H = logsumexp(a,c,d) − b_stage。正值支持“其他三项合在一起比近处更可能”。它不能单独区分走错和未到。

1. 门口路径检查当前位置是否在外，G 是否至少 −1，以及近期路线冲突或“被判 elsewhere 且目标在前方”等证据。如果不足，继续检查历史待完成和明确未完成条件。
2. 将门口路径和 Z + H 取强者，与阈值 1.5 比较，形成 ASENA 的基础终点报警。最终保留还需 specific、S > 0、R ≥ 1.5、G ≥ 2、H ≥ 0 中至少一项。若保留候选碰到 guard，则压下。
3. 若上一步没有成立，可走 continued_approach。要求 H 存在且至少 0.5，基础拟停为 short，ahead、outside 同时成立，G 至少 −1，之前存在目标词线索，当前再次出现目标词，其间有至少一次估计前移。此路径即使 b 为 0 也可能生效。

**StreamVLN。** 基础终点报警为 Z ≥ 1.5。另做同证据上的核验，要求 specific、S ≥ 2 或 G ≥ 2 至少一个成立，再由“待完成”路径支持，最后经过 guard 保护。

1. 核验为真，且基础报警为真，则保留。若基础报警为假，须同时有 specific、outside 和至少一个额外支持（ahead、S > 0、G ≥ 1）。
2. 核验未过时的兜底要求基础已报警、当前未判 here、b = 2、S > 0、G ≥ 1，且满足“疑似已离开目标区且原文不要求折返”或 R ≥ 1.5。命中理由为 endpoint_after_conflict。
3. 其余情况不正式报警。STOP 已经作为提案被记录，这条离线监督路径不会替专家决定是否重新启动。

### D.3 严格报警、宽松复核与首报

```text
base_review  = 基础校准报警 OR b >= 1
strict(t)    = 本窗最终规则是否命中正式报警
wide(t)      = strict(t) OR base_review
仅存疑         = wide(t) AND NOT strict(t)
放行           = NOT wide(t)
first_alarm  = 最早的 strict(t) 对应帧号，未发生时为空
early        = 存在非拟停窗口使 strict(t) 为真
stop_only    = 存在正式报警 AND NOT early
```

当基础强判断被最终过滤时，仍可能留在宽口径。仅存疑不是一次额外模型调用。首报后可以继续产生新的报警、存疑和放行，整条轨迹的严格计数始终最多一次。同一条轨迹早报后在终点又报警，归入“拟停前已报”，不重复进入“只有拟停时才报”。

## 附录 E　可直接交给 AI 推演的真实窗口记录

下面表格从保存的实际录制与问答重建，采用精简字段。观察与模型假设不保证正确，不能用后续任务结果回填历史决策。F、L、R 表示前进、左转、右转。STOP 单独标记。每条的动作时间从第 0 帧开始。所有帧号只在本条轨迹内有效。

