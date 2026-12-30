# StreamVLN OpenNav-100 · Recovery 记忆消融

2026-12-30 08:27 UTC · [V3-B 自建 Harness 500 条](../../api_branch_v001/run_20261230_v3b_500_01/README.md)已登记并排队。三组记忆消融全部正式评分后自动启动。StreamVLN、ASENA 各跑 OpenNav 100 与 RxR F 150，完整 MDW，直连 Sol high，最多 15 个并发恢复会话。此前取消的 RxR D、E 600 条保持取消。

2026-12-30 07:55 UTC · [OpenNav-100 三组消融效率记录](efficiency/README.md)已从第一条回补。独立进程每分钟按复核、选路、执行统计工具、图像、Token 和耗时，Qwen 监督单列，附同任务和种子的完整 V3-B 对照。原实验配置不变。 记录进程位于 tmux 独立服务 `ptx-v3b-efficiency-1230` 的 `ledger` 会话，最终导出到本实验 outputs 目录的 `efficiency/efficiency.zip`。

2026-12-30 07:45 UTC · 用户取消后续 RxR D、E 600 条（StreamVLN 和 ASENA 各 300 条）。排队进程已按 halt.json 退出，未启动任何样本。当前 300 条消融继续，完成后不再启动本批。

2026-12-30 UTC 登记。目标是估计 Codex 在 Recovery 中读取时空记忆与进度记忆对导航结果的影响。沿用[完整 V3-B](../run_20261229_v3_prompt_01/b_full/README.md)的 100 条任务、顺序和 seed。每组独立从原始环境起点开始，不从其他实验借用轨迹、监督结论或模型回答。三组共 300 次导航。[原版和完整 B 的同任务对照](full_b.csv)已冻结。原版为 52/100，SPL 0.4558，完整 B 为 68/100，SPL 0.4998。完整 B 是历史对照，当时使用独占专家的调度，异步监督到达时机可能与本次不同。

| 组别 | 允许读取的 MDW 记忆 | 屏蔽内容 |
|---|---|---|
| [禁读时空](no_spatiotemporal/README.md) | 进度 | 时间线、分叉点、历史动作摘要、未复核尾段以及进度中复制的观测事实和接近描述 |
| [禁读进度](no_progress/README.md) | 时空 | 目标切分、完成证据、当前目标、终点判定及每个历史窗口内重复的 proof 与相关错误标记 |
| [两者均禁读](neither/README.md) | 无 | 两组记忆及上述派生字段 |

## 可见范围

屏蔽从首次报警复核开始，覆盖同一会话的方案选择、实际执行，以及同一任务后续每次报警。Qwen4 完整 MDW 正常生成、保存并使用两种记忆，保留完整监督和报警流程。[过滤实现](visibility.py)仅在 Recovery 读取侧生成独立视图。每组都允许原始路线指令、报警与当前帧号、拟停标记、显式按帧号查看原始 RGB、转向和前进行动反馈。Codex 自己先前已完成的交还记录在三个条件下都保留。自动按记忆选图始终关闭。

禁读进度会同时失去用于交还的目标编号。为避免通过工具校验、错误信息或自动拼接读取原目标切分，执行阶段仅按原指令的句末标点和分号划分原文片段。模型选择要复用的起点，依旧用相同的 handoff 工具拼接原文。禁读时空时沿用完整进度的原始目标编号。因而禁读进度的差异也包含失去 MDW 目标切分的影响。

## 固定条件与记录

基于 97912868e306dab573976c3e703f0e7d714f5d62 和登记时的工作区。保留[原始提示](b.md)、[原启动清单](source_b.json)，各组同名 outputs 目录的 launch.json、source 包含实际提示、字段定义、可读列表和代码快照。模型为 StreamVLN，导航 seed 100，监督 seed 2，500 步共享预算，每条至多三次实际恢复，单次接管无额外步数限制。每 10 步并行监督，STOP 同步。Codex-peng 经既有代理使用 gpt-6.2-sol high 普通速度。沿用[共享专家调度](../run_20261230_v3b_transfer_02/README.md)，至多 4 对空闲 GPU 和 10 个并发 Codex 进程。复核误报后原状态放行，偏航和不确定进入原三阶段恢复，交还保留实际仿真环境和任务预算。

每个报警目录保存完整 snapshot.json 及具体交给复核的 recovery_input.json。进入恢复后另存 recovery/select_input.json 和 execute_input.json。按同任务 ID、同 seed 对照原版、完整 B 与各组，报告 SR、含失败的平均 SPL、相对完整 B 新增和损失的成功例数。技术中断、在途任务另计。没有同条件的 Sol 全接管记录时记 NA。

## 后台顺序

等待[首批 400 条](../run_20261230_v3b_transfer_01/README.md)全部正式评分。核验三张评分表的任务 ID、seed、在途和重试状态。三组消融全部完成后再启动[RxR D、E 的 600 条](../run_20261230_v3b_rxr_de_02/README.md)。每 30 秒检查前序进度，自动选取空闲 GPU 对。等待进程不占卡。

从仓库根目录运行，以下命令只需执行一次。

~~~bash
Z=experiments/agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01
ZO=outputs/agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01
(source ../../../envs/activate-streamvln.sh && python -B "$Z/prepare.py" && python -B "$Z/check_inputs.py")
bash "$Z/start.sh" --prepare-only
tmux -L ptx-v3b-open-ablate-1230 new-session -d -s monitor -c "$PWD" "umask 077 && exec python3 -Bu '$Z/after.py' >>'$ZO/monitor.log' 2>&1"
~~~

同名 outputs 保存 dependency.json、tracking.jsonl、运行时 status.json、concurrency.json 和轨迹。report.py 导出逐条成绩及在途明细。结束后 finish.py 写入 paired_all.csv、comparison.json 和各组说明。启动前已通过三种可见性设置共 9 轮模拟输入检查，并验证重复 ID、缺少评分、错误 seed 或运行中的前批无法放行。

2026-12-30 06:45:45 UTC 已启动后台监测，进程 1160306。已核对三组任务 ID、可见字段与代码快照，当前等待前批评分。

2026-12-30 07:35 UTC · 按用户要求调整队列。完成首批 400 条后，先跑 StreamVLN OpenNav-100 三组记忆消融，再跑 RxR D、E 各专家 300 条。两批调整前均无导航任务启动，原登记和等待记录保存在同名 outputs 加后缀 `_queued_0734utc` 的目录。五组任务、模型、提示和评测协议逐项核对一致。 消融等待进程 1194528。

2026-12-30 07:38 UTC · 首批完成，已启动三组消融。调度进程 1195240。首轮 4 对 GPU 均已加载并开始处理任务，顺序为 StreamVLN / Qwen4。禁读时空使用 3/2、4/7，禁读进度使用 1/0，两者均禁读使用 6/5。延续动态分配和 10 路 Codex 上限。

## 2026-12-30 11:01 UTC · 消融调度记录 1195240，完成，已评分 300/300。

以下按各组已评分的同 ID、同 seed 对照，平均 SPL 含失败。

禁读时空记忆。原版 52/100（52.0%），SPL 0.4558。完整 V3-B 68/100（68.0%），SPL 0.4998。消融 69/100（69.0%），SPL 0.5159。相对完整 V3-B 新增成功 8 条，损失 7 条。技术中断 0 次。

禁读进度记忆。原版 52/100（52.0%），SPL 0.4558。完整 V3-B 68/100（68.0%），SPL 0.4998。消融 69/100（69.0%），SPL 0.5126。相对完整 V3-B 新增成功 12 条，损失 11 条。技术中断 0 次。

两种记忆均禁读。原版 52/100（52.0%），SPL 0.4558。完整 V3-B 68/100（68.0%），SPL 0.4998。消融 67/100（67.0%），SPL 0.5043。相对完整 V3-B 新增成功 7 条，损失 8 条。技术中断 0 次。
