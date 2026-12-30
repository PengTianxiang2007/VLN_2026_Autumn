# Recovery 暂定版 · v001

2026-12-29 · [ASENA + MDW 并行监督 + Recovery 暂定版 v001 · OpenNav-100](run_20261229_asena_opennav100_01/README.md) 已新增一个 ASENA 工作进程的独立队列，10:33 UTC 启动本机排队。与 StreamVLN 共用同一实验协议，分别按各自原版配对。

2026-12-29 · [StreamVLN + MDW 并行监督 + Recovery 暂定版 v001 · OpenNav-100](run_20261229_stream_opennav100_01/README.md) 已整合为单一入口，09:19 UTC 启动本机等待队列，按同 ID、seed 与原版 R2 配对。

2026-12-29 按用户指定，将当前完整流程标记为暂定版。第一步 V1 保持固定。后续迭代另存版本，保留本次[选版记录与源码指纹](locked.json)和[版本索引](../current_best.json)。尚未完成在线导航评测。

2026-12-29 UTC，基于 97912868e306dab573976c3e703f0e7d714f5d62 和工作区内已固定的 [V1](../alarm_review_v001/run_20261229_opennav100_mdw_once18_01/README.md)。本次实现并验证在线执行路径，不启动模型评测，保留之前的离线复核结果。

第一步复用完整 MDW 与 V1。第二步由同一 Agent 连续观察、转向、选择策略、执行纠偏并改写剩余指令。优先在当前位置识别原指令要求的支路，必要时实际回到选错的路口。只用当时可见的前视图和任务内记忆。

## 执行路径

[运行入口](../../../scripts/run_branch_recovery.py)支持 OpenNav-100 的 StreamVLN、ASENA。两个模型各自使用原有导航环境。每个运行只加载一次导航模型和一次 Qwen4 监督模型，按任务清理导航会话。

1. [MDW 监督](../../../core/evo_recovery/mdw_reader.py)使用 [MDW 完整版](../../deviation_progress/rxr500/run_20261228_qwen4_detailed_01/final/candidate_MDW.json)，Qwen4-35B-A3B-UD-Q4_K_M，seed 2。每 10 步检查，拟停优先。保存分叉点，普通区间监督不回读上次分叉点。
2. [V1 复核与交还](../../../core/evo_recovery/branch_episode.py)使用当前报警时刻的 MemoryBank、原始指令、近期动作、拟停信息及最多 18 张图。按固定 V1 单次请求 Sol high，只返回复核结论。误报保留专家上下文、队列和待执行动作。只有误报直接放行。偏航（含拟停错误）与证据不足均进入第二步。保留原始复核结论，证据不足时由恢复 Agent 查询历史和观察现场，确认应继续的方向。
3. [单循环恢复](../../../core/evo_recovery/branch_recovery.py)重新提供本次快照和 V1 图像。Agent 可以查历史画面、分叉、目标进度及监督窗口，也可原地左右转向。每次动作工具返回执行后的前视图。无需转向时可直接选择。两步均通过 Codebot Responses 直连，使用 gpt-6.2-sol high。第二步在同一会话中保留工具结果和图像，每轮只执行一个工具。
4. 模型显式调用 `choose_recovery` 选择一次策略。正确支路是当时按原始指令应进入的入口或通行方向。仅看到返回通道、原路口或大厅，不能说明该支路可见。无需看完整条路线或最终目标。若只是过早拟停，依据原路线的继续方向判断，不虚构分叉。
5. 交还前必须根据最新画面确认朝向。交还时清空专家历史和旧动作，按当前位置、当前朝向与新指令开启独立的专家会话。监督继续保留原始任务和累计轨迹，外部动作计入同一预算，接管过程中不嵌套新接管。后续报警沿用 V1 选图、提示与解析规则，并保留先前报警记录。历史首报评测的限制不变。

|当前视野与难度|选择|执行|
|---|---|---|
|正确支路可见，普通行走和转向即可到达|原地改写 `rewrite`|无需额外平移。恢复短句引导专家走向正确支路。|
|转向后仍看不到正确支路|物理接管 `takeover`|找到当时走错的分叉点，实际回退，核对路口并对准正确入口。|
|支路可见，但距离远到容易发生歧义或跟随错误|物理接管 `takeover`|与上一行相同。由 VLM 综合判断，不设固定米数阈值。|

物理接管的参照帧必须来自模型已经看过的历史画面，可先调工具补看。优先依据实际出错的位置，不能直接假定最新的分叉点就是偏航点。选择前禁止前进，只有物理接管可以前进。每次转向 15°，前进尝试上限为 25 cm，可连续执行同一动作若干次。没有瞬移、读取位姿、读取评分或代替专家 STOP 的工具。物理交还须有实际前进尝试且模型确认回到了分叉点。是否真的到达、是否朝向正确仍由模型目视判断，动作计数无法证明成功。

## 指令交还

`handoff` 使用当前帧号和朝向确认。原地改写必须有 `recovery` 短句。物理接管已经调好朝向时可省略该短句。模型按实际进度指定 `resume_goal`（从 1 开始），跳过已完成部分。仅当首个未完成目标受当前朝向或部分完成影响时，通过 `adapted_goal` 局部适配。随后程序从原文直接截取剩余指令，保持原有顺序、限定条件和终止要求。模型需避免把恢复短句已覆盖的转向或穿越再说一遍。

单次接管不设独立的动作数或工具调用次数上限。沿用任务级设置，默认全程 500 步、最多 3 次干预。原地转向和前进均计入全程步数，至少保留一步给专家。工具参数不合规时返回错误，允许 Agent 在原会话纠正。通信失败、预算用尽且无法交还等技术中断不会恢复旧动作或伪造成功。日志中的 `strategy` 区分原地改写和物理接管，`option` 沿用执行器的动作统计口径，单纯转向也会计入外部动作。

## 本地使用

在仓库根目录运行。以下检查不启动模型，不需要密钥。

```bash
../../../envs/streamvln/bin/python -B scripts/run_branch_recovery.py --check --expert streamvln
../../../envs/asenavln/bin/python -B scripts/run_branch_recovery.py --check --expert asenavln
../../../envs/streamvln/bin/python -B -m unittest discover -s tests -p 'test_branch_recovery.py' -v
```

在线运行示例使用两个已确认空闲的不同 GPU 和全新输出目录。可在隐藏提示中输入 Codebot 密钥，也可使用已有的 `RECOVERY_API_KEY` 环境变量。导航 seed 100。示例未执行。

```bash
source ../../../envs/activate-streamvln.sh
python -Bu scripts/run_branch_recovery.py --expert streamvln --ids 11 70 \
  --gpu "$NAV_GPU" --qwen-gpu "$MDW_GPU" \
  --output "outputs/agent_recovery/branch_recovery_v001/$RUN_ID"
```

运行目录包含启动配置及源码快照。每个任务保留 `events.jsonl`、`memory.json`、图像与 `result.json`。每次报警单独保存 `alarm-*/snapshot.json`、`review.json`。进入恢复后另存 `recovery/context.jsonl`、用量和 `handoff.json`，中断时保存 `interrupted.json`。

## 2026-12-29 本地验证

[10 项模拟测试](../../../tests/test_branch_recovery.py)通过，覆盖误报放行、证据不足进入恢复、单次接管连续前进 49 步后交还、转向改写、回退交还、远距离歧义、错误工具调用、任务总步数限制、中断、原文续接和重复报警。两个专家的配置检查通过。用已有 OpenNav-100 记录回放 `open_asena-1056`（途中，第 20 帧）和 `open_asena-516`（拟停，第 44 帧），共 8 次既有监督输入、两份首报快照及 V1 图片帧号和标签均一致。未调用在线模型或启动仿真，尚无本版 SR、SPL 或实际恢复率。
