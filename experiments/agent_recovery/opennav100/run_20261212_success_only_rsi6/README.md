# OpenNav100 十轮 RSI，仅向 Improver 提供成功标签

2026-12-12 UTC，v2 记忆优化已通过离线验证。08:21:44 UTC 从独立 W0 启动。基于 [Terra 六轮版](../run_20261212_terra_fast_rsi6/README.md)，沿用工作区 Git `85b1f9e` 和本地未提交的 OpenNav100、RxR 接管代码。

## 目的与设置

检验仅用每个任务结束后的二元成功标签和在线可见经验能否改进接管。独立 W0，同一批 OpenNav100 原始起点、指令和 seed 100，每轮 100 例，计划从六轮延至十轮。StreamVLN 常驻 GPU，Qwen 监督，Terra high 接管，Astra xhigh 复盘。首段最多 500 步，首次报警后共享 300 次移动，最多接管三次。配对原版的 SR 和全部已评分样本的平均 SPL 仅用于评测。

## v2 变更

旧版 Sol 全量实验第 2 至 8 轮的 386 次接管中，80 次是同一次尝试内的重复接管，25 次主动读取过技能文件，没有一次调用 `run_skill`。这些数字反映工具使用情况。Agent 还可能参考提示词中的动作序列，直接通过 `step` 执行。

[接管流程](recovery_memory.py) 和 [记忆管理](memory_bank.py) 继续沿用 Notes、Cases、Skills。W0 只有初始说明，W1 起默认提供一个只读的 `skills/review.js`，可以一次查看当前图像、检查点和已有的局部历史帧。

| 机制 | v2 行为 |
|---|---|
| 同次接管记录 | 每次 `handoff` 自动在当前 intervention 写入 `handoff_memory.json`。记录实际接管动作、步数、交还指令，以及可选的进度估计和待核查事项。仅同一 attempt 的后续接管看到。StreamVLN 只接收剩余指令 |
| 控制上下文长度 | 仅自动注入 `notes/shared.md`（最多 2200 字符）、当前案例和至多 3 个适用技能的用途、触发条件及参数示例。其余文件可按需查询 |
| 案例更新 | Improver 用 `record_case` 保留成功经历、失败经历和下一步假设，每项最多 420 字符。系统按实际标签放入成功或失败栏。可用 `keep_best` 保留更好的旧经历，或用 `retire` 移除过时经历。被替换的卡片存入 `cases/episode-N_rK.md`，K 是原记忆库版本号 |
| 技能使用 | Improver 用 `write_skill` 登记脚本及适用范围，`list_skills` 检查状态，`retire_skill` 停用脚本。系统优先推荐本任务的技能，通用技能作为补充。接管模型决定是否执行，移动前仍须核对当前画面 |
| 使用记录 | 每次接管产生 `memory_usage.json`。区分自动注入、技能推荐、主动读写和技能实际执行，记录脚本版本、调用工具类型和动作帧范围。复盘只接收按允许字段重建的记录。原始参数、工具回复和交接笔记均不开放 |

技能状态由系统按同一任务、同一脚本版本计算。首次执行前为 `Proposed`，实际完整执行后为 `Observed`。若至少两轮执行过且对应任务成功，标为 `Supported`。停用后为 `Deprecated`，无法执行。重复调用在同一轮只记一次，失败、部分执行和仅返回 observe 的调用不计入支持次数。修改脚本代码后重新积累证据。整题成功无法证明某个技能或某一步动作有效。

接管模型仍可在私有工作区写 Notes。案例、技能和技能统计由复盘工具统一维护，`skills/catalog.json` 由程序生成。记忆库版本协议为 `opennav100-success-only-v2`，拒绝载入旧协议的记忆。

## 复盘可见范围

[success_evidence.py](success_evidence.py) 从每条已评分的轨迹中重新构造复盘材料。[success_run.py](success_run.py) 将这些材料交给独立的 Improver 会话，沿用 Terra 的接管与并发队列。每轮都重新从原始起点开始，上一轮复盘可与下一轮首段并行。发布完成之前不派发新一轮的接管。

| 入口 | 可见内容 |
|---|---|
| 提示词与 `evidence.json` | 任务 ID、指令、该次任务的二元 `success`、报警帧、动作计数、接管范围、交还指令及技能调用计数 |
| `list_evidence`、`read_evidence` | 重新生成的 `trajectory.jsonl` 仅含全局帧号和动作。各次接管的检查点仅含局部帧号、可用时刻、报警及 Qwen 的判断与进度估计。另提供过滤后的记忆使用记录 |
| `see_frame` | 已经历的第一视角 RGB 图像和帧号 |
| 记忆工具 | 本实验的共享记忆副本，包括 notes、cases、skills |

评测程序仍独立保存原始评分和模拟器日志。复盘工具不能直接打开这些文件，也不提供原版成绩、SPL、目标距离、位姿、绝对朝向、深度、碰撞标志、参考路线或目标坐标。原始工具会话与接管进程的私有工作区也不向复盘开放。分页在重新生成的材料上进行。左转、右转等动作与指令中的方向词保留，模型仍可自行推测相对方向。

`policy.json` 和各版记忆的 `revision.json` 用于校验复盘协议和记忆来源。只接受干净的 W0 和同协议的后续版本。复盘最多尝试三次，失败则停止，保留已完成任务以供续跑。调度进程退出时释放其占用的资源。

## 运行记录

2026-12-12 UTC，用户要求暂停并改跑 [ASENA 六轮 RSI](../run_20261212_asena_rsi6/README.md)。第 6 轮于 11:57 完成，第 7 轮已使用 W6。停止新派发，等待在途工作写回后释放 StreamVLN 及第三个 Qwen。12:16 核对第 7 轮 45 份正式评分，成功 32/45（71.1%），平均 SPL 0.6061。配对原版成功 25/45（55.6%），平均 SPL 0.5030。其余 55 例保留在队列。见[逐例记录](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/paused-for-asena.md)。后续可按下方命令恢复，不自动重启。

2026-12-12 UTC，按用户要求追加四轮，使用同一输出目录和同一批任务。后台会话 `opennav100-v2-r7-r10` 等待六轮调度器 PID `2911652` 正常退出并释放 GPU 3，再用下方命令接续。第 6 轮的 100 份正式结果用于生成 W6，第 7 至 10 轮依次使用 W6 至 W9。复盘期间每轮首段照常运行，接管等待对应记忆发布。原有轮次的评分和记忆不改写。详见[续跑配置](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/launch-r7-r10.json)、[源码快照](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/source-r7-r10.tar.gz)和[续跑日志](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/queue-r7-r10.log)。

2026-12-12 08:29:22 UTC，启动三路调度进程 `2911652`（tmux 会话 `opennav100-v2-3lane`）。先在 GPU 3 预热新增的独立 Qwen。08:32:45 UTC，三个监督服务已就绪，通知双路调度器停止派发。原工作进程完成当前阶段并写回磁盘，三路调度器等待独占队列锁后续跑。

| 通道 | StreamVLN GPU | Qwen GPU | 本机监督端口 |
|---|---:|---:|---:|
| supervisor0 | 2 | 7 | 48385 |
| supervisor1 | 0 | 5 | 59077 |
| supervisor2 | 1 | 3 | 51933 |

每条通道的两个模型分别常驻显存，各用一个 GPU。一个导航进程只请求自己的 Qwen 服务。每段导航由空闲的通道领取，交还后的片段可以换通道。接管仿真仅在 GPU 4、6 调度，最多 20 路。复盘期间继续首段导航，报警排队至新记忆发布。第三个监督服务由 [third_supervisor.py](third_supervisor.py) 启动并在队列退出时关闭，原两个服务独立保留。表中的第三个端口由系统动态分配，重启后以 `supervisor2/config.json` 为准。

2026-12-12 08:34 UTC，三个导航进程均在处理任务，三个 Qwen 服务均已完成推理请求。扩容前保存的 11 份评分 SHA-256 校验全部通过。见[扩容快照](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/source-3lane.tar.gz)、[扩容配置](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/launch-3lane.json)和[逐例核验](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/scaleout_check.md)。

最初于 2026-12-12 08:21:44 UTC 在 `zuhao-torch` 启动，tmux 会话 `opennav100-success-v2`，主进程 PID `2896722`。StreamVLN 两路导航分配在 GPU 2 和 0，独立接管池最多 20 路。Recovery 使用 `gpt-6.1-terra` high，Improver 使用 `gpt-6.3-astra` xhigh。均请求 `priority`（`/fast`），实际模型、推理强度、服务等级由会话启动时校验。不得回退其他模型。

[运行目录](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/) 记录每轮任务与复盘。见 [启动快照](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/source.tar.gz)、[队列状态](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/status.json) 和 [启动配置](../../../../outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/launch.json)。启动记录仅说明任务配置，最终结论以正式配对评测为准。

## 入口

三路续跑使用以下命令。`--rounds 10` 指总轮数，已完成的轮次自动跳过。运行前等待旧调度器完全退出，避免重复启动第三路监督服务。已有双路正在工作且需要先预热新服务时，可额外加 `--wait-for-queue`。该选项等候旧队列主动释放锁，不自行停止旧进程。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-streamvln.sh
python -Bu experiments/agent_recovery/opennav100/run_20261212_success_only_rsi6/success_run.py --three-lanes --rounds 10
```

独立输出目录为 `outputs/agent_recovery/opennav100/run_20261212_success_only_rsi6/`。保留同一任务的跨轮记忆与成功监督，不能据此衡量未见任务泛化。

## 离线验证

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-streamvln.sh
python -B -m unittest discover -s experiments/agent_recovery/opennav100/run_20261212_success_only_rsi6 -p 'test_*.py' -v
```

七项 CPU 测试通过，覆盖三路分派、接管等待与跳过已评分任务，以及交接记录与隔离、案例归档与上限、技能执行及状态变更、使用反馈过滤、发布与旧记忆隔离。另在临时目录中读取 Terra 旧版首轮 100 个任务的 182 份动作与检查点文档，逐条核对了成功标签。用 Episode 748 的真实历史图像通过 QuickJS 执行 `skills/review.js`，取回第 77、48、71、76 帧。测试函数代替了在线模型，没有产生新导航成绩或正式记忆库，尚不能据此判断 SR 或 SPL 的变化。
