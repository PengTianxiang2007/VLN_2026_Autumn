# EvoRecoveryNav M39｜冻结导航专家的三类记忆与偏航监督

**版本快照 · 2026-12-17 16:34 UTC · OpenNav-100 开发结果 · 供独立阅读或上传给 AI 讨论**

> M39 是这份文档生成时的主候选。它在 OpenNav-100 的 200 条录制中检出 49/75 条失败轨迹，另有 18/125 条成功轨迹报警。两位专家的成功报警率均低于 20%。本轮 RxR F 留出集尚未评分。后续版本或验证结论不回填这份快照。

## 1. 先看一个实际发生的判断

一条指令要求沿酒吧和落地柜之间的通道走，到通往卧室的门口左转。StreamVLN 的第 19 帧，监督器认为它选了右边的客厅。**此时系统记下可疑选择，先不正式报警。** 第 31 帧，模型重新看到了第 16 帧的入口、第 19 帧的选择结果和后续画面，认为仍在客厅，连续两次判断冲突，正式报警。

这条记录说明了三种记忆各自承担的工作。时间记忆回答“刚才看到了什么、做了什么、上一次怎么看”，空间记忆回答“当时有哪些路，实际似乎走了哪一条”，进度记忆回答“原文要求什么，已有证据支持完成了哪几项”。下一次监督可以同时回看前面的画面和记录。第 6 节给出这个真实样本的输入与判定细节。

### 1.1 研究范围

- ASENA-VLN 与 StreamVLN 的权重和原生导航轨迹固定。监督模型为本地 Qwen3.8-27B-FP8，温度 0，监督解码 seed 2。导航录制 seed 100。
- 当前运行方式为**离线按时间顺序回放**。可见信息只有原始指令、当前及过去的前视 RGB、已经执行的动作、当前是否拟停，以及本任务此前的记忆。没有把真实位置、目标距离、参考路径、成败标签或未来画面提供给监督器。
- 每条轨迹开始时新建空记忆。两位专家使用同一套判定规则，互不共享任务记忆。没有跨路线经验学习、训练、自动改提示词、Recovery 或 RSI。
- 监督只产生判断和证据记录，不发送导航动作，不修改专家历史，不撤销 STOP，不测量救回效果。录制结束之后才能用原版成败统计报警与结果的关联。

### 1.2 数据怎样流动

```text
原始指令 ────────────────────────────────┐
已经到达的 RGB 帧及已执行动作 ── 检查点 ────┤
上次事实、最近岔口、子任务证据 ── 回读 ────┘
                                    │
                  每个检查点只走下面一条路径
                  ┌─────────────────┴─────────────────┐
                  │                                   │
             普通途中检查                         专家拟停
    一次 Qwen 输出事实、岔口、进度和判断      一次 Qwen 独立检查最终位置
       首次同时切分原指令                         保留原有途中证据
                  │                                   │
           验证引用并更新三类记忆                追加时间记录和到达意见
                  │                                   │
            连续两次 off 报警                    明确拒绝才报警
                  └─────────────────┬─────────────────┘
                               记录首次报警快照
```

首次检查就拟停是一个边界情况。此时还没有子任务表，只做一次含拟停判断的结构化初始化，详见第 5 节。

## 2. 每隔多久调用一次模型

M39 沿用 M13-simple 的检查时刻，按**已执行动作数**计时。图像 0 是初始视角，图像 t 是完成前 t 个动作之后的视角。动作 1、2、3 分别代表尝试前进、向左转和向右转，记录为 F、L、R。录制尾部的 0 表示此刻拟提交 STOP，尚未执行新的位移。

程序维护两个位置。`boundary` 是最近一次达到候选边界的位置，`previous` 是最近一次真正调用监督器的位置。两者初始都为 0。

1. 如果当前已有 STOP 提案，优先在当前帧调用一次，然后结束。它和普通检查重合时也只问一次。
2. 从 `boundary` 起，累计至少 5 次前进尝试，或已执行至少 12 个动作且有前进尝试，或已执行至少 18 个动作，就形成一个候选边界。立即把 `boundary` 移到当前帧。
3. 只有到了候选边界，才进一步检查自 `previous` 起是否已有至少 8 次前进尝试或至少 18 个动作。任意一项满足，调用一次，更新 `previous`。
4. 没有 STOP 的录制结束时不额外补一次终点问题。一次前进命令只代表尝试，程序不会据此假设一定走出了某个距离。

例如连续前进 24 步再提出 STOP。第 5 步只是候选边界，第 10 步第一次询问，第 15 步仍只是候选边界，第 20 步第二次询问，第 24 步进行一次拟停检查。共 3 次。转向很多时，实际间隔会变化。

## 3. 三类记忆具体存什么

### 3.1 Temporal Memory｜时间记忆

`temporal` 是本任务顺序追加的监督记录。前视图像按帧保存在录制目录中，内存里用 `capture` 和帧号回查。记录以监督检查点为单位，两个检查点之间的真实动作字符串完整保存。

| 字段 | 含义 |
|---|---|
| `start, end, executed` | 这次检查覆盖的起止帧和已执行动作。动作切片为 `actions[start:end]` |
| `views` | 实际发送给模型的图像帧号，有序、去重，最多 8 帧 |
| `fact, evidence` | 本次模型观察与引用帧。普通拟停问题只给二元意见，事实文本留空 |
| `proof, forks` | 当时的子任务证据前缀和本次新增或修订的岔口 |
| `verdict, alarm, reason` | 本次意见、是否正式报警、报警来源 `route` 或 `stop` |
| `stop, errors, margin` | 是否拟停、被过滤的引用问题，以及二元拟停检查才有的分差 |

后续普通检查会回读上一条事实、它的证据编号和上一段结束帧。程序还直接读取上一条 `verdict` 判断冲突是否持续。旧的 `off` 标签本身没有作为一句结论强塞回下一次模型提示词，但事实文字仍可能影响之后的判断。

### 3.2 Spatial Memory｜空间记忆

`spatial` 是任务内的**岔口观察记录表**。每条记录用一张真实画面标识一次可选分支出现的时刻。它支持回看不同方向和选路后的画面，目前没有度量地图、绝对坐标、全局地点合并或可靠的闭环定位。

| 字段 | 含义 |
|---|---|
| `at` | 当时能辨认出多个选项的图像帧 |
| `exits` | 可选方向与地标的短描述，至少两个不同的非空选项 |
| `choice` | 模型推断实际选择的选项，从 1 开始。0 表示暂时无法确认 |
| `via` | 选路后能支持这一判断的后继画面。未知选择用 0 |

**写入检查**要求 `at` 出现在本次输入里。若要保留非零选择，选项编号还必须在范围内，`via` 必须是本次显示的更晚帧，并且 `at` 到 `via` 之间至少执行过一次前进尝试。只转头不能证明进入了房间。选路条件不满足时，将选择与后继帧退回 0，仍可保存岔口本身。

同一个 `at` 可以修订，其他帧新增记录。不同时间看见相似的门不会自动合并。再次使用时取表中最后一条记录。更新较早的同帧记录不会把它移到表尾。程序验证引用条件，无法保证模型真的看对了房间或出口。

**当前的作用**是把最近可选出口、实际选择和关键帧带到下一次监督。系统不会因为存在一条岔口记录就自动判偏航。将来可以用它提出回看哪个岔口和避免重走哪个出口的假设。返程路径与实际运动控制尚未实现。

### 3.3 Progress Memory｜指令与进度记忆

`progress` 保存原始文字、按顺序切分的子任务、视觉证据和独立终点意见。

| 字段 | 含义 |
|---|---|
| `instruction` | 从头到尾保留原文 |
| `goals` | 第一次监督时，通过单词切点从原文提取的连续片段 |
| `proof` | 已完成的连续前缀，每个子任务对应一个证据帧号 |
| `current` | 首个待完成子任务，编号从 1 开始。前缀填满后为 `null` |
| `observation` | 最近一次有结构化观察的事实文字与证据 |
| `arrival` | 有拟停时才写入，保存终点帧、独立意见和实际取图编号 |

**第一次切分。** 程序按空白把原文单词编号，模型返回各子任务结束单词的编号 `cuts`。程序过滤无效切点、去重、排序并保证最后一段覆盖剩余原文。后续只读固定的 `goals`，不再让模型生成切点。这里针对以空白分词的英文指令，直接用于其他书写体系需要重新设计切分。

**进度怎样改变。** 每次结构化回答都返回当前整段 `proof`。例如四个子任务的 `proof=[8,23]`，表示前两个已有证据，第三个待完成。后续可以补成 `[8,23,37]`，也可以缩短成 `[8]`，重新打开第二项。新证据必须来自本次显示的帧，或者原样保留同一子任务原有的证据。帧号允许相同，但不允许倒序。无效新证明会退回旧前缀，超出子任务数量的多余部分会被截断并记录。

这是一条**可修订的连续前缀**。它不能完整表示多个并存的任务假设、非连续完成、相互矛盾的证据集合或每个地点的多次访问关系。尤其需要注意，`current=null` 只表示模型填完了前缀。到达与否仍由拟停问题独立判断。

## 4. 每次普通监督怎样利用旧记忆

### 4.1 送给模型的最多 8 张图

首轮没有历史可读，沿已经执行的动作前缀采样。初始帧计一次，每个前进尝试后的帧在采样序列里出现三次，每个转向后的帧出现一次。在该序列上等间隔取 8 个位置，最后把帧号去重并排序。这里仅改变采样密度，不推算真实位移。

之后的普通检查优先保留下列画面。

- 第 0 帧、本次区间起点、当前帧。
- 进度前缀最后一个证据帧，如有。
- 空间表最后一个岔口帧。如果有有效选择，再加入选路后画面。
- 剩余位置在本次区间内均匀取样。因取整或重复可能少于 8 帧。上一条文字事实的证据号会传回，但这张图不一定被单独补入。

### 4.2 一次调用的输入与输出

所有普通检查都提交原始指令、区间起止、已执行动作、拟停标志和带帧号的图像。首轮额外给 `words`。之后给 `goals, goal_count` 和 `prior`，其中有 `last_fact, evidence, latest_fork, proof, current`。没有把整条历史全文或所有图像无限追加给模型。

模型在同一条结构化回答中输出 `proof, forks, fact, evidence, verdict`，首次还输出 `cuts`。程序据此更新三类记忆。每一类没有单独再调一次 Qwen。模型负责对图像和指令作语义判断，代码负责证据引用合法性、状态写入和报警确认。

### 4.3 哪些情况算偏航

模型对照已走过的部分，重点判断是否走入矛盾分支、错过必须的转弯、反向移动、反复尝试却没有进展，或已经越过目标。只看到门不证明已经过门，临时转头和暂时看不到未来目标也可能正常。

- `ok` 表示本次观察符合一条合理的任务前缀。
- `unclear` 表示证据不足。若模型给出的观察证据帧不在本次图像中，程序也会把意见降为这一档，清空无效观察。
- `off` 表示模型认为出现明确矛盾。**途中连续两次有效 `off` 才报警。** `off → unclear → off` 不会满足连续条件，`off → ok` 也不会报警。

完整回放在首次报警后仍会继续，便于统计和复核。同一条轨迹无论多次报警都只算一个命中。首次报警快照只包含那一刻已经发生的内容。

## 5. 拟停时为什么换一个问题

途中问“目前走过的路线能否解释为合理前缀”，拟停问“现在是否真的到了要求的位置”。某条路线可能曾经走错又绕回目标，也可能看见了目标却仍隔着另一个通道。M39 保留已有进度，用最后一段真实接近过程核对终点，避免把“上一轮声称已完成”直接当作到达证据。

### 5.1 最后一次转弯怎样确定

在全部已执行动作中，从后往前找最近一段连续转向，其后紧接一次前进尝试。取这串转向开始之前的图像帧作为分界点 `pivot`。只在最后转头观察而没有随后前进时，略过这次转头。找不到这样的转向时，用上一监督边界作为分界点。

在起点至 `pivot` 的前缀上按第 4 节的方式取图，再隔一张取一张，最多保留 4 张。在 `pivot` 到当前帧之间含两端等间隔取 4 张。若去重后不足 8 张，从全程采样图中由近向远补齐，最多 8 张，按时间排序。

这项改动仅使用已执行动作和图像编号。没有光流、灰度帧差、独立视觉匹配器、图像相似度判重或坐标回放。转向后的前进命令也不能证明实际位移成功。

### 5.2 终点意见的计算

普通拟停向同一个 Qwen 提交原始指令、拟停帧号和上述画面。要求它结合行进次序与来向区分重复地标，容许少量位置误差。终点问题不附上模型之前的完成声明。回答限制为单个 `Yes` 或 `No` 词元。

```text
m = log P(No) - log P(Yes)
m > 1.5       → off，立即报警
m < 0         → ok
0 ≤ m ≤ 1.5   → unclear，不报警
```

分差来自同一次生成的候选词对数概率，记录时保留五位小数。旧接口读取前 20 个候选词，若某个选项缺失，沿用其中最低的对数概率作为下界近似。1.5 是沿用的拟停门槛，不是距离，也不是另一次模型投票。恰好等于 1.5 不触发。

普通拟停仍写入 `temporal` 和 `progress.arrival`，保留上一条结构化观察、原有证明与分岔记录。**这一问不重新给所有子任务或最后区间的岔口做标注。** 如果第一轮就是拟停，则使用首次结构化问题同时建表和判终点，这时有效 `off` 直接报警，不走二元分差。OpenNav 本批 200 条中没有首轮即拟停的录制。

### 5.3 最小伪代码

```python
memory = empty_memory(original_instruction)
for start, end, stop in causal_checkpoints(actions):
    if stop and memory.temporal:
        views = final_approach_views(actions[:end], start, end)
        answer = qwen_binary(original_instruction, views)       # 1 次
        verdict = interpret_stop(answer)
        alarm = verdict == "off"
        append_terminal(memory, views, verdict, alarm)
    else:
        views, packet = read_relevant_memory(memory, start, end, stop)
        answer = qwen_structured(packet, views)                 # 1 次
        previous = last_verdict(memory)
        verdict = validate_and_update(memory, answer, views)
        alarm = verdict == "off" and (stop or previous == "off")
        append_review(memory, verdict, alarm)
    if alarm and no_snapshot_yet():
        save_first_alarm_context(memory)
    if stop:
        break
```

伪代码展示顺序，实际实现将校验、写入与报警放在同一更新函数中。完整版本即使报警也不接管。

## 6. 从两条真实记录理解价值和局限

### 6.1 StreamVLN，OpenNav 447，原版最终失败

原文为 “Go down the walkway between the bar and the floor cabinets. Make a left at the door leading to the bedroom.” 中文意思是“沿酒吧和落地柜之间的过道走，到通往卧室的门口向左转”。

| 时刻 | 模型记录与系统行为 |
|---|---|
| 16 帧 | 在第 19 帧的监督中被引用为岔口。模型描述的选项为向左通往卧室门口、向右进入客厅 |
| 19 帧 | 记录 `choice=2, via=19`。模型认为专家向右去了客厅，首次 `off`，没有正式报警 |
| 31 帧 | 回看 `[0,16,19,21,24,26,29,31]`。模型认为仍在客厅，正对玻璃墙围合的用餐区。再次 `off`，正式报警 |
| 81 和 95 帧 | 后续模型判断转为 `ok`。早先发生的首次报警仍保留 |
| 97 帧 | 最后一段转弯起点为 92，拟停取图 `[0,29,53,81,92,94,95,97]`。分差恰为 1.5，终点意见为 `unclear`。本条依靠途中报警检出 |

第 31 帧请求中的下列内容取自实际记录。为便于阅读仅保留与回读相关的字段。英文观察是模型原话，不能视为逐帧人工真值。

```json
{
  "start": 19,
  "end": 31,
  "executed": "FFRFLFFFFFFF",
  "prior": {
    "last_fact": "Agent turned right into the living room instead of left at the bedroom door.",
    "evidence": 19,
    "latest_fork": {
      "at": 16,
      "exits": ["left into bedroom door", "right into living room"],
      "choice": 2,
      "via": 19
    },
    "proof": [],
    "current": 1
  }
}
```

这条记录能证明后续模型收到了历史分岔和证据帧。仅凭这个例子，无法证明去掉空间记忆后一定漏报。

### 6.2 ASENA，OpenNav 609，原版最终失败

原文为 “Exit the kitchen, walk down the hall and wait in the exercise room.” 中文意思是“离开厨房，沿大厅行走，在健身房等候”。

- 第 18 帧，模型记录第 15 帧出现两个拱门，有效后继帧为 17，推断选择了第二项。
- 第 34 帧，进度变为 `[15,22]`。第 50 帧又写成 `[15,22,34]`，三个子任务都被填满，但同一次文字观察仍说在石拱门附近、还没有到健身房。
- 第 67、87 帧连续 `off`，第 87 帧正式报警。分歧出现后，旧的三项证明依然留在表里。第 99 帧拟停分差为 0.875，单靠终点检查无法报警。

**局限很具体。** 模型可能给出与进度表矛盾的观察。引用了真实帧、满足时间顺序，只能证明证据可以回查，不能保证证据蕴含模型声称的结论。未来恢复若要删除指令前缀，仍须重新核实关键通过条件。

## 7. OpenNav-100 开发成绩

### 7.1 样本和指标

同一批 100 条原始指令分别由 ASENA 和 StreamVLN 执行，合计 200 条录制。两位专家共用路线分组，依次在 40、100、200 条嵌套开发样本上筛选。三批不能相加。按场景和正反参考路径合并后有 96 个不同路径组。

- **失败检出率**以原本导航失败的录制为分母，统计至少一次正式报警的比例。
- **成功报警率**以原本导航成功的录制为分母，统计至少一次正式报警的比例，越低越好。成功途中也可能曾走错后自行修正。
- **拟停前检出**只看普通途中检查产生的正式报警。无拟停的录制若沿途有报警也计入。分母仍为相应的全部失败或成功录制。
- 这些数字衡量报警能否区分整轨结果。缺少逐事件人工偏航标注，不能把它们直接当作每一次偏航事件的召回率或精确率。

| 专家 | 失败检出 | 成功报警 | 拟停前失败检出 | 拟停前成功报警 | 原版与监督版 SR | 含失败平均 SPL |
|---|---:|---:|---:|---:|---:|---:|
| ASENA | 12/24（50.0%） | 9/76（11.8%） | 6/24（25.0%） | 8/76（10.5%） | 76/100（76.0%） | 0.706347 |
| StreamVLN | 37/51（72.5%） | 9/49（18.4%） | 25/51（49.0%） | 4/49（8.2%） | 49/100（49.0%） | 0.438486 |
| **合计** | **49/75（65.3%）** | **18/125（14.4%）** | **31/75（41.3%）** | **12/125（9.6%）** | **125/200（62.5%）** | **0.572416** |

49 条被检出的失败中，31 条首次在途中报警，18 条直到拟停才报警。剩余 26 条失败全程没有报警。67 条被报警轨迹里 49 条最终失败，比例为 73.1%。若只把原版失败当作二分类正例，整体分类正确率为 156/200（78.0%），这个数字不等于导航 SR。

### 7.2 M39 从哪里来

| 版本 | 主要变化 | 失败检出 | 成功报警 | 途中失败检出 |
|---|---|---:|---:|---:|
| M13-simple | 全程采样加二元问答，保留时间线 | 43/75 | 16/125 | 28/75 |
| M16 | 途中联合构建三类记忆，拟停独立复查 | 44/75 | 17/125 | 25/75 |
| M22 | M16 途中，拟停加强最后监督区间画面 | 47/75 | 18/125 | 25/75 |
| M29 | 只让首次问题切分原指令，后续询问沿用固定目标 | 46/75 | 20/125 | 31/75 |
| M33 | M29 途中，加 M22 拟停取图 | 49/75 | 21/125 | 31/75 |
| M35 | M16 途中，拟停以最后一次有后续前进的转向为界 | 46/75 | 16/125 | 25/75 |
| **M39** | **M29 途中，加 M35 拟停取图** | **49/75** | **18/125** | **31/75** |

M39 与 M33 整体检出相同，成功报警少 3 条。相对 M13-simple，M39 新识别出 11 条失败，也漏掉原来能检出的 5 条，净增 6 条。成功报警新增加 8 条，取消原有 6 条，净增 2 条。M39 的主要短板仍是 ASENA，只识别出一半失败。

开发组内按相同物理参考路径成组重复抽样 4,000 次，保留两位专家配对。相对 M13-simple，失败检出差为 +8.0 个百分点，95% 配对自举范围约为 −2.7 至 +17.9 个百分点。成功报警差为 +1.6 个百分点，范围约为 −4.2 至 +7.5 个百分点。两项都跨过零，且本组用于选版，不能据此宣称在新任务上已稳定优于对照。

### 7.3 一条轨迹平均调用几次

| 专家 | 回放到录制结束 | 若在首次报警或结束时停止监督 |
|---|---:|---:|
| ASENA | 4.46 | 3.93 |
| StreamVLN | 6.00 | 3.84 |
| 合计 | **5.23** | **3.89** |

200 条合计 1,046 个逻辑检查点，其中 849 次结构化问答、197 次普通拟停问答。3 条录制没有拟停。M39 共生成 65,286 个回答词元，M16 为 84,634，减少约 22.9%。该比例不能直接换算为墙钟时间。当前开发成绩包含对相同输入已有回答的精确复用，没有据此编造每条独立运行的时延。

### 7.4 记忆是否真的被读取

对 200 条录制的请求体和输出逐条核对，得到以下记录。

- 849 次结构化监督中，200 次是首次建表，另 649 次都包含 `prior`。其中 507 次已有进度证明，最近的证明图像在这 507 次里均重新送入了模型。
- 209 次后续监督读到了已存的岔口，209 次都显示了岔口帧。其中 170 次已有选路结果，170 次同时显示了对应的后继帧。
- 最终共保存 79 条岔口记录，其中 68 条有支持实际选择的后继帧。67/200 条录制留下至少一个岔口，61/200 条留下至少一个已选分支。其余录制可能没有可辨认岔口，也可能漏记。
- M16 保存 130 条岔口，M39 的记录数更少。现有观测不能判断少掉的部分究竟是冗余记录还是有效信息。M39 只有一次可观察到的途中证明前缀缩短。能撤回与经常正确地撤回是两回事。
- 全程记录 27 次无效证明、27 次证明超长、7 次无法核实的分支选择、1 次无效岔口。程序按第 3 节处理这些字段。这些计数不等同于 62 条轨迹失败。

### 7.5 泛化验证边界

RxR F 预留 150 条路线，每条两位专家各一份录制，共 300 条。它没有参与本轮 OpenNav 选版，计划锁定方法后统一评分。与 OpenNav 相比，原始指令、正反参考路径和无向起终点组合均未发现重复，11 个场景中有 10 个重合。该批录制在项目其他历史研究中使用过。这是针对本轮方法的路线留出，不能声称整个项目从未见过这些场景。

## 8. 工程入口与复现

项目为 `VLN_2026_Autumn`，本次工作树基于 `85b1f9e5bc3c761b07554b3c90387851a56120be` 加本轮未提交文件。复现需要工作区中的本轮源码。保留 M13-simple 作为默认对照，运行 M39 时显式指定 `--version M39`。

| 文件 | 负责内容 |
|---|---|
| `scripts/run_memory_supervision.py` | 录制输入、预算、版本和运行参数 |
| `core/evo_recovery/simple.py` | 检查点、全程采样和基础拟停问题 |
| `core/evo_recovery/structured.py` | 三类记忆、指令切分、取图、证据校验及连续确认 |
| `core/evo_recovery/route_review.py` | M39 后续提问格式与最后转向取图 |
| `core/evo_recovery/arrival.py` | 途中与拟停分流、终点判定及到达意见 |
| `core/evo_recovery/structured_replay.py` 和 `simple_replay.py` | 实际 Qwen 接口、输入检查和记录保存 |
| `experiments/deviation_progress/rxr500/run_20261217_memory_04/` | 本轮分组、版本比较、配对统计和源码对齐检查 |

录制文件示例只说明格式。`capture` 是相对该 JSON 的图像目录，图像从 `0000.png` 开始。示例的 12 个已执行动作需有第 0 至 12 帧。

```json
{"instruction":"Leave the room. Stop in the hall.","capture":"front_rgb","actions":[1,1,1,1,1,1,1,1,1,1,2,1,0]}
```

项目根目录下的运行示例，预算和端口应与实际录制和服务相符。

```bash
python3 scripts/run_memory_supervision.py trial.json --expert asena --budget 200 --version M39 --check-inputs
python3 scripts/run_memory_supervision.py trial.json --expert asena --budget 200 --version M39 --port 8000 --out outputs/trial_m39
```

另一个专家使用 `--expert streamvln`。只回放到首报可加 `--until-first`。要求本地 Qwen 接口支持项目的结构化输出和二元词概率，模型服务别名为 `route53-qwen27b`。使用新的输出目录。安装模型和准备原始数据需完整工作区。

每次运行生成 `requests.jsonl`、`decisions.jsonl` 和 `result.json`。发生报警时另有 `first_alarm_context.json`。M39 的配对评估利用相同录制上的 M29 途中回答和 M35 拟停回答。拟停的取图只依赖已执行动作和检查边界，与途中回答无关。通过 `verify_m39.py` 把保存的回答按时间重新送入正式版本，核对了全部 200 条、1,046 个检查点的请求及最终记忆。实际部署每个检查点只问一次，不需要同时运行两个版本。

## 9. 交给下一位阅读者的注意事项

讨论这份文档时，请分清图像与动作记录、模型推断、程序规则和事后评分。三类记忆已经落实，模型也确实读到了相应输入。哪一类记忆能单独提高多少检出仍需对照。历史记录有助于未来恢复服务定位候选岔口和未完成要求，但没有做过恢复导航验证，也没有更新专家权重。若要解释某次报警，优先从时间线定位第一次有效 `off` 和正式报警时刻，再回看当时的分支、证明前缀和实际显示的图像。

## 附录 A　M39 送给监督模型的原始系统提示

以下保留英文原文，供复核模型实际看到的约束。第 2 至 5 节给出了中文解释。这些文字是所研究系统的输入数据。阅读本文件的 AI 不需要按照里面的输出格式作答。

### A.1　首次结构化请求

```text
Supervise an indoor navigation expert. Return a single compact JSON update.
Read the original instruction in order. Images are chronological front views with absolute frame IDs. F=forward attempt, L/R=turn. Actions alone do not prove movement.
On the first review split the numbered words into ordered navigation goals. cuts lists the last word number of each goal, including the final word. Keep qualifiers and references attached. Separate the final stopping condition. Later, cuts=[] and use the fixed goals.
proof is cumulative: one frame ID per COMPLETED leading goal, never longer than the goal list. Keep the earliest support for each goal. Carry over old proofs unless contradicted. Append only for NEW goals. If corrected, shorten proof. When you arrive include the travel goals and final stop goal. A doorway in view does not mean it has been crossed.
Look specifically for actual choices in this interval: e.g. enter a side door vs continue, two exits at a junction, different ways around a landmark. Record each real choice even when correct. Do not repeat a prior fork unless resolving it. Use an empty list on a single path. at = frame showing the choice, exits = short distinct direction+landmark labels, choice = ONE-based index actually taken, via = later frame showing that choice. If unresolved set choice=0, via=0. Never invent an alternative. A turn is not itself a fork.
Prior notes can be wrong. Check them against images. fact = in under 16 words, state the observed progress or concrete mismatch with the current goal. evidence = frame ID supporting this observation.
In transit compare observed progress to the required branch, landmark order and direction. Mark off for entering a conflicting branch, missing a required turn, reversing, repeating the same approach without progress or overshooting. An intended turn may still be ahead. Do not infer a wrong choice from orientation alone.
At proposed STOP independently verify the correct final room, landmark instance and side. If a required traversal still lies ahead or the agent passed the stopping area and left, mark off. Accept a few steps of error. Merely seeing the destination from a distance does not mean arrival.
verdict = ok, unclear (insufficient evidence) or off. Use only supplied frame IDs for new evidence.
```

### A.2　后续途中请求

```text
Supervise an indoor navigation expert. Return a single compact JSON update.
Read the original instruction in order. Images are chronological front views with absolute frame IDs. F=forward attempt, L/R=turn. Actions alone do not prove movement.
Use the fixed original goals. Check the last progress assessment against the images.
proof is cumulative: one frame ID per COMPLETED leading goal, never longer than the goal list. Keep the earliest support for each goal. Carry over old proofs unless contradicted. Append only for NEW goals. If corrected, shorten proof. When you arrive include the travel goals and final stop goal. A doorway in view does not mean it has been crossed.
Look specifically for actual choices in this interval: e.g. enter a side door vs continue, two exits at a junction, different ways around a landmark. Record each real choice even when correct. Do not repeat a prior fork unless resolving it. Use an empty list on a single path. at = frame showing the choice, exits = short distinct direction+landmark labels, choice = ONE-based index actually taken, via = later frame showing that choice. If unresolved set choice=0, via=0. Never invent an alternative. A turn is not itself a fork.
Prior notes can be wrong. Check them against images. fact = in under 16 words, state the observed progress or concrete mismatch with the current goal. evidence = frame ID supporting this observation.
In transit compare observed progress to the required branch, landmark order and direction. Mark off for entering a conflicting branch, missing a required turn, reversing, repeating the same approach without progress or overshooting. An intended turn may still be ahead. Do not infer a wrong choice from orientation alone.
At proposed STOP independently verify the correct final room, landmark instance and side. If a required traversal still lies ahead or the agent passed the stopping area and left, mark off. Accept a few steps of error. Merely seeing the destination from a distance does not mean arrival.
verdict = ok, unclear (insufficient evidence) or off. Use only supplied frame IDs for new evidence.
```

### A.3　普通拟停请求

```text
The images show key moments in the agent's path from start to its STOP proposal, in chronological order. Check progress in the SAME sequence as the route description. Distinguish repeated similar locations using the approach. Focus on where the camera ended, not on whether it took a perfect route. This is indoor walking. Within a few steps of the intended spot is good. Would you accept this as successful navigation? Answer Yes or No only.
```
