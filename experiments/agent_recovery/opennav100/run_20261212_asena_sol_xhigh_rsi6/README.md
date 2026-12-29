# ASENA-VLN-4B 在 OpenNav100 上的六轮 Sol RSI
## 六轮最终结果

2026-12-12 21:17 UTC，六轮共 600 份评分已全部写入，每轮使用相同的 100 例和 seed 100。成功数依次为 78、84、85、86、85、86，平均 SPL 依次为 0.6741、0.7380、0.7480、0.7558、0.7454、0.7627。第 6 轮使用 W5，共接管 27 例、29 次。相对 ASENA 原版的 76/100（76%）、平均 SPL 0.7063，10 例由失败变为成功，0 例由成功变为失败。原版 StreamVLN 成功 49/100（49%），平均 SPL 0.4385。第 5 轮 150 号任务的监督请求超时后已重试，最终按导航失败计入。见[六轮逐例报告](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/final_paired_r1_r6.md)。

第 1 轮混用两套接管配置，W1 复盘启用 /fast，W2 至 W5 复盘关闭 /fast。成绩反映同批任务的跨轮学习。如需衡量泛化，应固定记忆并在独立任务上评测。

清理程序于 21:17:17 UTC 确认三路 ASENA 和三路 Qwen 已释放。六个原 GPU 进程均已退出，权重和实验记录保留。

## 六轮结束后的模型释放

2026-12-12 21:07 UTC，按用户要求安排本次运行结束后释放模型。一次性[清理程序](release_after_sol.py)在 tmux 会话 `opennav100-sol-release-after-r6` 中等待调度器 `3585716` 释放运行锁。调度器负责关闭三路 ASENA、接管仿真和 GPU 3 的 Qwen。清理程序核对六轮各 100 份评分，确认 GPU 7、5 的两路 Qwen 无在途或排队请求后关闭服务，并用 `nvidia-smi` 检查六个模型进程是否退出。权重、轨迹、评分与记忆保留。实际执行状态见[释放记录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/release-after-sol.json)和[日志](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/release-after-sol.log)。

## 19:23 UTC 续跑配置

2026-12-12 19:23:20 UTC，按用户要求单独调整复盘服务等级。Sol 6.2 high 接管继续用 `priority`（/fast），Astra 6.3 xhigh 从第 2 轮复盘生成 W2 起使用 `default`（关闭 /fast）。三路导航、20 路接管上限、接管首次及后续工具调用的 30 分钟等待时限均保持不变。复盘期间，下一轮首段导航并行，报警任务等对应记忆发布后接管。

第 2 轮最后一例正常评分后切换，前两轮共 200 份评分与已发布的 W1 保留。调度器 `3585716` 使用原 tmux 会话名 `opennav100-asena-sol-high-fast-rsi6`，目标仍为总计 6 轮。见[切换记录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/before-resume-04/switch.json)、[评分校验值](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/before-resume-04/score_hashes.json)、[续跑配置](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/launch-resume-04.json)、[源码快照](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/source-resume-04.tar.gz)及[调度日志](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/queue-resume-04.log)。

## 18:45 UTC 续跑记录

2026-12-12 18:45:20 UTC，原 Terra 组已完成 10 轮，使用现有 Sol 目录和独立 W0 继续至第 6 轮。调度进程 `3543860`，tmux 会话 `opennav100-asena-sol-high-fast-rsi6`。当前入口 `sol_run.py` 单独校验 Terra 已完成第 10 轮，Sol 总轮数仍为 6。保留历史目录名中的 xhigh，实际会话以[续跑配置](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/launch-resume-03.json)及各次接管的 `session.json` 为准。

接管用 `gpt-6.2-sol` high，复盘用 `gpt-6.3-astra` xhigh，均启用 `priority`（/fast）。[两种会话初始化检查](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/sessions-resume-03.json)均已通过，检查只创建临时会话，未发送推理任务。三路导航与接管并行，接管上限 20 路，首次及后续工具调用等待上限均为 30 分钟。

[已评分的 89 例](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/before-resume-03/score_hashes.json)保留原结果，原接管配置为 Sol xhigh、default。[中断的 11 例](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/before-resume-03/resume_cases.json)在 W0 下从导航起点重新尝试。第 1 轮汇总包含两种配置，不能单独归因于 high 或 /fast。第 2 轮使用该配置，记忆从包含第 1 轮全部 100 例的复盘中演进。比较配置时应注明这一切换点。另见[续跑前状态](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/before-resume-03/status.json)、[续跑源码](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/source-resume-03.tar.gz)与[调度日志](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/queue-resume-03.log)。

## 原始实验设置

2026-12-12 UTC，Git `85b1f9e` 加本地改动。首次运行等[前一组 Terra 实验](../run_20261212_asena_rsi6/README.md)第 6 轮全部 100 例评分完成并释放队列后启动。新实验使用独立的干净 W0，从第 1 轮开始，不继承 Terra 的任何轨迹、评分或记忆。每轮仍为同一批 100 个原始任务，seed 100。[ASENA 独立评测](../../../reproduction/asenavln_opennav100/run_20261212_01/README.md)提供配对原版成绩。

初始配置的接管使用 `gpt-6.2-sol` xhigh，复盘使用 `gpt-6.3-astra` xhigh。两者显式指定 `default` 服务等级，均关闭 `/fast`。启动时核对实际会话设置。与前一组的差异包括接管模型、推理强度和两类会话的服务等级。复盘沿用 success-only v2，仅使用二元成功标签和允许的在线观测。上一轮复盘期间允许下一轮首段导航，报警任务等待新记忆发布。

三路 ASENA 和 Qwen 使用 GPU 2→7、0→5、1→3，GPU 4、6 承担接管仿真，接管并发上限为 20 路。模型整模常驻，交还时重置视觉历史和动作队列。首段 500 步，报警后共享 300 次移动，最多接管 3 次。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/sol_run.py
```

[输出目录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/) 下的 `transition.json` 记录切换条件与状态，实际推理进度见启动后写出的 `status.json`。Terra 中途退出时继续等待原实验完成，避免提前切换。

## 首次排队记录

2026-12-12 14:28:58 UTC 启动等待进程 `3334850`，tmux 会话 `opennav100-asena-sol-xhigh-rsi6`。本地会话初始化检查返回 Sol 6.2 xhigh 和 Astra 6.3 xhigh，服务等级均为 `default`。检查未发送推理任务。已验证第 5 轮以及第 6 轮未满 100 条均不满足启动条件，模拟第 6 轮满 100 条时可通过。见[切换状态](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/transition.json)、[启动配置](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/launch.json)和[源码快照](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/source.tar.gz)。

2026-12-12 15:11:33 UTC，Terra 六轮均已完成并释放队列，Sol 从独立 W0 启动。首轮实际接管会话记录显示 `gpt-6.2-sol`、`xhigh`、`default`。进度见[运行状态](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/status.json)。

## 第 1 轮中断记录

2026-12-12 16:04:20 UTC，调度进程退出。共 18 例记录到 45 次 Codex 进度超时，207 号任务第四次超时触发重试上限。最后一份 `status.json` 是退出前的快照，退出时的状态和错误已归档至 `before-resume-01/transition.json` 和 `before-resume-01/queue_error.json`。

同一批已评分任务中，Sol 成功 68/84（81.0%），平均 SPL 0.7339。ASENA 原版为 64/84（76.2%），平均 SPL 0.7199。StreamVLN 原版为 45/84（53.6%），平均 SPL 0.4823。Terra 第一轮为 67/84（79.8%），平均 SPL 0.7444。[逐例记录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/stopped-20261212-160420.md)另列 16 例未评分任务。这批结果不代表完整首轮。Terra 等待条件不变。

## 第 1 轮首次续跑

保留原 W0、84 份已有评分和待接管任务，继续处理未评分的 16 例。三路导航不变。Sol 接管并发上限从 20 调到 4。接管脚本原本在会话启动后最多等 5 分钟收到首次工具调用，之后每次返回工具结果最多等 10 分钟。续跑将这两个时限都放宽至 30 分钟。每次工具调用后重新计时。复盘及 Terra 的设置维持原值。

2026-12-12 16:27:08 UTC，使用原 tmux 会话名恢复调度进程 `3436080`。中断时的评分校验值和调度状态在 [before-resume-01](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/before-resume-01/) 中。本次运行的[配置](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/launch-resume-01.json)、[源码](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/source-resume-01.tar.gz)和[队列日志](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/queue-resume-01.log)均与首次启动分开保存。Terra 第 7 至 10 轮继续等待 Sol 完成六轮。

## 恢复 20 路接管上限

2026-12-12 16:32:39 UTC，调度器 `3437839` 恢复第 1 轮。此次仅将 Sol 接管上限从 4 调回 20，三路导航、首次及后续工具调用的 30 分钟时限、模型与服务等级均保持不变。调度器按需分配接管任务。切换时已保留 85 份评分及 15 例待续任务。见[切换前记录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/before-resume-02/)、[配置](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/launch-resume-02.json)、[源码](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/source-resume-02.tar.gz)和[队列日志](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/queue-resume-02.log)。

## 暂停 Sol，优先运行 Terra

2026-12-12 16:52 UTC，用户要求停止 Sol，先运行原 Terra 组。已停止 Sol 调度器、接管会话及其专用进程。第 1 轮正式评分 89 例，Sol 成功 71/89（79.8%），平均 SPL 0.7201。相同 89 例中 ASENA 原版成功 69/89（77.5%），平均 SPL 0.7285，StreamVLN 原版成功 46/89（51.7%），平均 SPL 0.4665。11 例在接管期间中断，保留历史轨迹，未计入评分。见[切换前状态与评分校验值](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/paused-for-terra-01/)及[逐例记录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/paused-for-terra-01/OpenNav100_ASENA_Sol_paused_20261212_165251.md)。未安排 Sol 自动重启。
