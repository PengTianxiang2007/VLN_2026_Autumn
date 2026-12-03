# RxR 剩余 76 条在线偏航报警恢复

在同一批 500 条在线导航中，对 126 条有原版正式评分的报警任务按 episode ID 剔除[前轮已评分的 50 条](../run_20261202_astra_medium50_01/README.md)，余下 76 条全取。[本轮清单](selection.json)。

沿用完整组冻结协议，按首次报警实际返回帧接管，提供当时已知的有效节点、估计进度及历史观测。Habitat seed 100，gpt-6.2-astra medium，经用户个人 Codex 登录和 7892 代理。GPU 1 启动时最多 38 个 Habitat 工作进程，空出位置即补下一条，每条上限 300 个移动动作。配对原版为相同 episode、相同 seed 的原生 StreamVLN 导航成绩。技术中断在单独目录重试一次。

运行命令为 `python3 -Bu -m experiments.recovery_ablation.rxr_online500.run_20261202_astra_medium_remaining76_01.run`。[运行清单与源码快照哈希](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining76_01/manifest.json) · [后台状态与正式配对评分](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining76_01/status.json)。

## 并发调整

2026-12-02 15:26（北京时间），按用户要求将 GPU 1 的并发上限由 38 调为 15。切换时已有 7 条正式评分，15 条原地续跑，另有 23 条在途任务退出并重新排队，共 54 条等待补位。切换后尚无评分的任务可在低并发下重新尝试，技术中断可再试一次。原始分数和各次尝试的日志独立保存。后续派发继续使用初始清单冻结的仿真和 Codex worker。

接续命令为 `python3 -Bu -m experiments.recovery_ablation.rxr_online500.run_20261202_astra_medium_remaining76_01.continue15`。[切换记录](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining76_01/concurrency_15.json) · [调度代码哈希](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining76_01/supervisor_15_source/hashes.json)。

首次 15 路交接在回收一个已结束的旧 worker 时因回执状态读取错误而中断。修正后于北京时间 15:28 使用 `continue15 --resume-interrupted` 接续，收回切换期间产生的第 8 个正式结果。其余 68 条从各自冻结的报警帧接续实验，使用新尝试目录。15 个实际仿真 PID 与队列登记逐项一致，另有 53 条等待补位。[恢复记录](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining76_01/concurrency_15_resumed.json) · [修正版调度代码哈希](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining76_01/supervisor_15_source/resume_01/hashes.json)。
