# GPU 1 上 55 条 RxR 无规则报警的双组 Codex 接管

从[无规则版 200 条评审](../../../deviation_progress/rxr30_v006/run_20261201_mixed200_action_rules_pair_01/README.md)取全部 55 条首次报警任务。两组共 110 次接管，各自从同一 episode 和 seed 100 的报警可用帧开始。先导 R007 以新 300 步协议在两组各跑一次，先导成绩独立保留。

完整组沿用[单例提示词](../run_20261201_r007_01/prompt.txt)，可读过去观测和本任务回退点清单。现场组采用[消融提示词](live_only.txt)，只开放 observe 和 step。两组各开独立 Codex 会话，模型 gpt-6.2-astra，推理 xhigh，使用个人登录和 7892 代理。两组均从当前 RGB 自主导航到停止。每例接管最多 300 个移动或转向，观察和 STOP 不计步。按原轨迹重放前缀，暂缓原版的终止 STOP，保留此前路程参与 Habitat 正式评分。

启动命令为 `python3 -Bu scripts/run_rxr_paired_checkpoint_recovery.py launch`。GPU 1 分配 5 个完整组和 5 个现场组工作位，各组完成一条补一条。技术中断在独立目录重试一次。后台监督进程保存逐组正式已评分 ID 对应的原版成绩，并单列两组共同已评分集合。代码基线 ba9159f19ec19f688b71a63503e47a98e377c550 加本次工作区修改，运行使用冻结的仿真驱动和 MCP 源码。

[任务清单、版本与哈希](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_pair55_gpu1_01/manifest.json) · [实时进度和配对 SR、平均 SPL](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_pair55_gpu1_01/status.json) · [各组动作和评分](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_pair55_gpu1_01/)。结果仅覆盖原无规则版曾报警的任务。

## 后台队列最终结果

- full：SR 53/55（96.36%），平均 SPL 0.528658。同 ID 和 seed 的原版：SR 16/55（29.09%），平均 SPL 0.167698。技术跳过 0 条。
- live_only：SR 42/55（76.36%），平均 SPL 0.442364。同 ID 和 seed 的原版：SR 16/55（29.09%），平均 SPL 0.167698。技术跳过 0 条。
