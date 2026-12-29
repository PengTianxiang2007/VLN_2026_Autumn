# EvoRecoveryNav M15｜一次监督更新三类任务内记忆

2026-12-17。M15 是独立实验版本。M13-simple 保留原始实现和默认入口。两者都只读离线轨迹，不接管、不恢复、不运行 RSI、不更新参数。

## 1. 一次检查到底发生什么

冻结的 Qwen3.8-27B-FP8 接收原始指令、上次检查至今已执行的动作、最多八帧真实前视图和上轮留下的少量记录。在一次结构化回答里，模型报告观察事实、走到哪一步、遇到哪些岔路、实际选择的分支估计，以及当前是否偏航。首次检查还要给出原文的子任务边界。没有另外的指令拆解调用、分支分类器或终点复核模型。

同一个监督器处理 ASENA 和 StreamVLN。输入不包含任务成败、真实目标、参考轨迹、位姿、轨迹剩余长度、路线 ID 或专家专用规则。已执行动作使用 F、L、R 表示。F 只代表一次前进指令。待执行的 STOP 会改变本次问题，不写成已执行动作。

```text
原指令 + 新动作 + 可用的历史与当前画面
                ↓
    读取上次观察、最近岔口、当前子任务和证据
                ↓
           一次 VLM 问答
                ↓
  核对帧号、分支编号和任务范围，更新三类记录
                ↓
  记录本次意见，按连续性判断是否报警，首报留快照
```

## 2. 三类记忆

一条路线维护一个对象。录制目录 `capture` 配合绝对帧号可定位到 `0000.png`、`0001.png` 等实际图像。记忆里保存引用，避免在每条记录里重复存图。每个任务独立初始化，目录是原始证据的一部分。

### Temporal Memory

`temporal` 按时间追加。每条记录包含 `start, end, executed, views, stop`，以及 `fact, evidence, verdict, alarm, reason`。还保留当时的 `proof`、变更的 `forks` 和字段校验记录 `errors`。因此即使模型后来修改进度，也能查到它此前看了哪些画面、采取了哪些动作、作了什么判断。

下一次监督读取上次观察和证据帧号。程序还读取上次的偏航意见，单次暂时偏离可以在下一次检查时消解。不会把之前的报警理由作为模型必须同意的结论。没有发生下一次检查的录制尾段只保留在原录制里。

### Spatial Memory

`spatial` 是按观察事件保存的岔口列表。每项只有四个字段。

| 字段 | 含义 |
|---|---|
| `at` | 能看到分支选择的帧号，作为本次岔口的引用 |
| `exits` | 至少两个不同的可选分支，使用方向和地标短语描述 |
| `choice` | 模型认为实际走过的出口序号，从 1 开始。0 表示未判明 |
| `via` | 支撑选择的后续帧。未判明时为 0 |

可以记录正确通过的岔口，也允许遇到岔口时暂时不知道走了哪边。如果模型更新同一个 `at`，当前列表保留新解释，旧解释仍在时间记录。相同房间的两次到访不会按外观强行合并。下一轮会带上最近记录的出口选项和选择，回看 `at` 及有效的 `via` 画面。

这一层回答的范围是“当时看到了哪些可能的路，后来像是走了哪条”。它没有全局坐标、图的边权、精确朝向或可通行性保证。`via` 必须晚于 `at` 且两者都在模型输入中，并且两帧之间至少执行过一次前进命令。只有转向时保留岔口，选择写为未判明。这项检查能排除物理上不可能的选择，无法证明实际穿门。对未来恢复而言，分支选择仍是需要看图复核的假设。

### Progress Memory

`progress.instruction` 保存原文。第一次问答同时向模型提供从 1 开始编号的单词，模型用 `cuts` 给出子任务末词序号。程序只按原文边界切分，保留最后一段，不生成新指令。即使切分不合理也保留原文供复核。只在第一次接受切分，之后模型偶尔重复输出的切点会被忽略。该版本在英语指令上试验，未验证无空格分词的语言。

`goals` 是有序原文片段。`proof[i]` 是第 i 个已完成子任务的证据帧，一个子任务只保留一个当前证据。模型返回一个连续完成前缀。`current` 指向第一个尚未完成的子任务，从 1 开始，全部完成时为空。`observation` 记录当前视觉事实和对应帧，便于区分正在接近、已经穿过和无法确认。进度不是单向计数器。模型可以缩短完成前缀，旧版证据仍可在 Temporal Memory 查到。

进度证据只接受本轮看过的帧，或原样沿用同一子任务已保存的证据。新旧证据应按时间非递减排列。无效引用保留原进度并记错，超出子任务数的多余证明被截去。未完成的子任务不能越过前面的空缺单独记作完成。这个近似适合线性指令，对并列要求和复杂回指有限制。全部子任务有证明也不能直接推导导航成功。

## 3. 什么时候调用，记忆怎样影响下一次观察

### 共同的检查时刻

两版共用 M13-simple 的 `checkpoints`。每累计 5 次 F、12 个动作且有 F、或 18 个动作，就形成一个内部边界。只在边界处检查自上次真实提问以来是否有 8 次 F 或至少 18 个动作。达到条件才提问。拟 STOP 总是优先，重合时只提一次。连续前进会在第 10、20、30 步等触发。没有拟停的截断录像不会自动补问终点。

### 读图和读记忆

- 第一次使用 M13-simple 的前缀取帧。前进结果帧在索引序列中占三份，转向占一份，沿序列均匀取最多八帧并去重。
- 后续优先保留起点、上一个检查点、当前帧、最近一个已完成子任务的证据、最近岔口和对应选择证据。重复帧号只保留一次。
- 剩余位置在普通检查时覆盖新动作区间，在拟停时覆盖整个已走前缀。最多八帧，按时间排序。证据引用和图像从未跨越当前时刻。
- 文本提供原指令、固定的有序子任务、本段动作、上一条观察、最近岔口、已完成前缀的各个证明帧号和当前任务号。没有把所有历史的模型解释堆进上下文。

因此记忆同时改变了模型实际看到的图与文字。程序没有做光流、帧差、传统视觉匹配、独立视觉编码、坐标估算或复杂打分。

### 判定

途中核对已经走过的路线是否符合原指令允许的前缀，特别看错过转弯、走入不符分支、折返或越过目标。允许小幅调整。拟停核对当前位置、地标实例及停止条件。模型产生 `ok`、`unclear` 或 `off` 三种意见。支持当前意见的 `evidence` 必须是本次实际展示的帧，引用无效时记作 `unclear`。分支和进度字段分别核对，不能用一个字段的格式检查替代视觉正确性。

途中连续两次 `off` 才报警，`ok` 和 `unclear` 会打断连续性。拟停时单次 `off` 即报警。这个外部确认规则沿用 M13-simple 的时序逻辑。M15 不再读取 Yes/No 的分差，也没有另加人工权重。一次判断即使没有报警，也会写入记忆。首次报警将当时已经发生的记录另存快照，后来的数据不会回填。

## 4. 从一条真实轨迹理解三类记忆的关系

开发样本 OpenNav 516，ASENA。原指令要求经过水槽和敞开的门，在棕色磨砂玻璃法式门处急左转，随后急右转，经过厨房，在沙发边桌旁等候。以下为模型的记录，不能视为人工复核的真值。

| 检查帧 | 模型使用的帧 | 完成证据 | 此刻保存和读取的内容 |
|---|---|---|---|
| 18 | 0、5、7、10、12、13、15、18 | 5、12 | 原文分成五段。第 15 帧报告左侧走廊和直行去客厅两个出口，用第 18 帧支持选择左侧 |
| 34 | 0、12、15、18、22、26、30、34 | 5、12、18、26 | 回读 12 的进度证据、15 的岔口和 18 的选择证据。报告接近沙发边桌 |
| 44，拟停 | 0、15、18、26、29、34、44 | 5、12、18、26、44 | 仍回看岔口和上一步的进度证据，判断已到达 |

现场抽查也能看到局限。第 18 帧能看到左侧入口，镜头正在转向，尚难证明已走入左侧走廊。第 22、26 帧仍可看到两边的通路。这说明记录选择和自动证明选择正确是两件事。现版保存可检查的原图和时间关系，未实现自动纠错或基于这条记录的回退。

## 5. 实验设计和结果

**开发与验证分开。** OpenNav 100 条路线按 SHA256 排序，前五条路线的两位专家共 10 条录制用于开发。随后冻结提示、读图、写入与确认规则。取另外 15 条 OpenNav 路线和 RxR E 前 10 条路线各配对 ASENA 与 StreamVLN，共 25 条路线、50 条录制，涉及 9 个场景。排序键为 m15-、批名 open 或 E、以及原始路线编号的直接拼接。开发的三个场景也出现在验证中。M13-simple 曾使用这些历史数据选版。这里检验 M15 在独立路线上的回顾表现，不能作为新场景盲测。同一路线的两个专家相关，样本量也较小。

M15 的回答由本轮真实 Qwen 推理产生。M13-simple 使用已冻结的同条专家录制、同一检查时刻的历史判定，逐条校验检查次数。导航 seed 100，Qwen 解码 seed 2，temperature 0，关闭思考。两者的模型输入和生成内容不同。M13-simple 每次只答一个 token，M15 在一次调用中生成结构化结果。回放进程中断后，已经完成的 11 条未重跑，8 条未完成的隔离后从头执行。完成一个任务只计一次，额外中断请求不计入方法的正常调用数。

**冻结和修正的区别。** 冻结提示与检测逻辑后，在原验证的 31 个分支记录中发现 2 个只有转向的选择证据。初版检出 10/20，拟停前 9/20，成功报警 1/30。只增加一条动作合法性检查，拒绝把纯转向当作实际选择。对受影响的 2 条验证录制和 1 条屏蔽录制重新推理，其余逐次比对输入与记录一致后复用。下表为修正后的交付版本，有 0 条主验证录制的整轨报警状态因此改变。修正发生在查看初版结果后，不能视为另一次独立测试。

**指标口径。** 失败检出率表示最终失败的录制里至少报警一次的比例。成功报警率表示最终成功里至少报警一次的比例，只反映误伤风险。成功轨迹也可能发生过自纠。拟停前统计不计仅在提出 STOP 时报警的任务。原版和监督共用导航动作，SR 和含失败的平均 SPL 相同。没有人工逐帧偏航真值，不能据此计算真实事件检出、岔口选择正确率或恢复收益。

| 数据 | 方法 | 失败检出 | 成功报警 | 拟停前失败检出 | 拟停前成功报警 | 原版与监督 SR | 共同 SPL |
|---|---|---:|---:|---:|---:|---:|---:|
| 全部验证 | M13-simple | 11/20 (55.0%) | 2/30 (6.7%) | 6/20 (30.0%) | 1/30 (3.3%) | 30/50 (60.0%) | 0.5396 |
| 全部验证 | M15 | 10/20 (50.0%) | 1/30 (3.3%) | 9/20 (45.0%) | 0/30 (0.0%) | 30/50 (60.0%) | 0.5396 |
| OpenNav | M13-simple | 8/11 (72.7%) | 1/19 (5.3%) | 5/11 (45.5%) | 0/19 (0.0%) | 19/30 (63.3%) | 0.6017 |
| OpenNav | M15 | 6/11 (54.5%) | 1/19 (5.3%) | 6/11 (54.5%) | 0/19 (0.0%) | 19/30 (63.3%) | 0.6017 |
| RxR E | M13-simple | 3/9 (33.3%) | 1/11 (9.1%) | 1/9 (11.1%) | 1/11 (9.1%) | 11/20 (55.0%) | 0.4463 |
| RxR E | M15 | 4/9 (44.4%) | 0/11 (0.0%) | 3/9 (33.3%) | 0/11 (0.0%) | 11/20 (55.0%) | 0.4463 |
| ASENA | M13-simple | 3/8 (37.5%) | 0/17 (0.0%) | 2/8 (25.0%) | 0/17 (0.0%) | 17/25 (68.0%) | 0.6275 |
| ASENA | M15 | 4/8 (50.0%) | 1/17 (5.9%) | 4/8 (50.0%) | 0/17 (0.0%) | 17/25 (68.0%) | 0.6275 |
| StreamVLN | M13-simple | 8/12 (66.7%) | 2/13 (15.4%) | 4/12 (33.3%) | 1/13 (7.7%) | 13/25 (52.0%) | 0.4516 |
| StreamVLN | M15 | 6/12 (50.0%) | 0/13 (0.0%) | 5/12 (41.7%) | 0/13 (0.0%) | 13/25 (52.0%) | 0.4516 |

相对 M13-simple，M15 新检出 2 条失败，失去 3 条原本的检出。成功轨迹新增 1 条报警，取消 2 条报警。不同数据批次和不同专家是同一组录制的两种切分，不能相加。若把每次 off 直接算报警，则检出 12/20 (60.0%)，成功报警 5/30 (16.7%)。此对照只改变读出方式，不重写模型输入。

### 实际读写情况

- 252 次监督各有一条模型请求，平均 5.04 次/录制。首轮之后的 202 次都带有历史记录。回放核对了每次输入和先前写入是否一致。
- 50 条录制共切出 224 个子任务，49 条在最后一次监督仍保留至少一个子任务证据。183 次调用重新展示了上次进度证据。完成前缀缩短 0 次，可能是纠错，也可能是丢失进度。
- 24 条录制有岔口记录，共 32 项。31 项带模型判断的出口选择，1 项仍不明确。78 次调用重新展示了岔口关键帧。按动作记录核对，其中 0 项的岔口与后继帧之间没有前进命令。即使有前进命令也不保证真的越过了分支。
- 1 次模型意见在校验后为 unclear。8 次更新带字段校验标记，按字段计有 extra_proof 5 次，invalid_proof 3 次。有效帧号只能证明模型当时可以看到该图。未人工标注每个子任务切点、分支和完成证明。
- 单卡运行一个常驻 Qwen 服务，最多八条录制并发。平均生成 107.2 token/请求，录制从开始处理到最后一轮回答平均 67.5 秒，包含并发等待。没有在同一负载下重测 M13-simple，因此不能用相同调用数声称耗时相同。

**进度的关键局限。** 44 条录制最终把所有子任务都标为已完成，其中 15 条最终导航失败，占全部失败的 15/20 (75.0%)。这说明模型能生成带帧号的进度，但进度表示带有过度乐观风险。存在帧引用只能说明证据可以回看，不能把最后一个证明直接当成终点成功标签。

### 关闭记忆读取的配对对照

取上述验证两批各自前五条路线，合计 20 条录制。屏蔽组仍使用同一首次指令拆解逻辑、当前窗口的动作与同一个监督提示，仍写出记录并用上次意见做连续确认。关闭上次观察、进度和岔口的文字回读，图像恢复为 M13-simple 的全程分布取帧。两组都重新向模型提问。这个对照联合改变回读与取帧，不能分辨单个记忆模块的因果贡献。它也没有去掉原指令、固定子任务或所有历史画面。

| 数据 | 方法 | 失败检出 | 成功报警 | 拟停前失败检出 | 拟停前成功报警 | 原版与监督 SR | 共同 SPL |
|---|---|---:|---:|---:|---:|---:|---:|
| 读记忆 | M15 | 3/8 (37.5%) | 0/12 (0.0%) | 2/8 (25.0%) | 0/12 (0.0%) | 12/20 (60.0%) | 0.4865 |
| 屏蔽回读 | M15 | 4/8 (50.0%) | 2/12 (16.7%) | 4/8 (50.0%) | 0/12 (0.0%) | 12/20 (60.0%) | 0.4865 |

20 条中有 3 条的整轨报警状态改变。每组 112 个检查点。两次真实生成中，3 条录制的首次切分不同，属于配对运行的额外差异。其中 0 条改变了整轨报警状态。分母很小，不能据此宣称三个组件分别有效。表中的回读组是上表验证集子集，没有再增加测试样本。

### 版本判断

与 M13-simple 比，M15 在这批数据中能在拟停前检出更多失败，整体少检出一条，成功报警也少一条。只比较有无回读的 20 条时，回读让两条成功轨迹避免报警，同时漏掉一条原能检出的失败。不能据此把提前检出改善归因于记忆本身。先保留 M15 为结构化监督候选，默认版本不变。后续最需要验证的是完成证据与终点是否真的一致，尤其是走近入口和已经跨过入口之间的差别。

## 6. 在仓库里使用

- 统一入口 scripts/run_memory_supervision.py，使用 --version M15。M13-simple 是原版入口，支持显式指定。
- 算法在 core/evo_recovery/structured.py，输入输出在 core/evo_recovery/structured_replay.py，检查点和首轮取帧复用 simple.py。
- 实验目录 experiments/deviation_progress/rxr500/run_20261217_memory_01。运行脚本、逐条结果和验证记录与在线判定分开。输入录制以 JSON 提供 instruction、capture 和 actions。capture 是图片目录，0 只能出现在动作末尾。
- 下面示例中的端口与预算应当与本机 Qwen 服务和原导航设置一致。模型服务名为 route53-qwen27b，输出目录应为空缺路径。

```bash
python3 scripts/run_memory_supervision.py trial.json --version M15 --expert asena --budget 500 --check-inputs
python3 scripts/run_memory_supervision.py trial.json --version M15 --expert asena --budget 500 --port 8000 --out outputs/trial_m15
```

requests.jsonl 保留问答、帧号和计时。decisions.jsonl 保留每次更新。first_alarm_context.json 仅在报警时写入当时的三类记忆，可配合 --until-first 停在首报。result.json 是本次实际审查结束时的全量状态。快照里的录制路径仍指向原始目录，任何未来消费者都必须遵守当时的帧边界。代码不调用恢复、不发导航动作，也不做共享写回。

## 7. 固定提示和模型回复格式

下面是实际系统提示和结构约束。中文含义和字段写入方式见第 1 至 3 节。日期和任务成败不进入提示。图像依次附在 JSON 文本后，每张图都有对应的 Frame 编号。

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

```json
{
  "type": "object",
  "properties": {
    "cuts": {
      "type": "array",
      "items": {
        "type": "integer"
      }
    },
    "proof": {
      "type": "array",
      "items": {
        "type": "integer"
      }
    },
    "forks": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "at": {
            "type": "integer"
          },
          "exits": {
            "type": "array",
            "items": {
              "type": "string"
            }
          },
          "choice": {
            "type": "integer"
          },
          "via": {
            "type": "integer"
          }
        },
        "required": [
          "at",
          "exits",
          "choice",
          "via"
        ],
        "additionalProperties": false
      }
    },
    "fact": {
      "type": "string"
    },
    "evidence": {
      "type": "integer"
    },
    "verdict": {
      "enum": [
        "ok",
        "unclear",
        "off"
      ]
    }
  },
  "required": [
    "cuts",
    "proof",
    "forks",
    "fact",
    "evidence",
    "verdict"
  ],
  "additionalProperties": false
}
```
