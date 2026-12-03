# GPU 0 常驻 Qwen 的 55 条完整组接管

使用[上一轮 55 条完整组](../run_20261201_pair55_gpu1_01/README.md)的逐例原始输入，保持报警实际可用帧、英文 prompt、历史观测、checkpoings.json、Habitat seed 100、完整路径评分及接管后 300 移动动作预算。恢复 agent 改为本机 route53-qwen27b，GPU 0 常驻 Qwen3.8-27B-FP8，Codex 配置 medium。GPU 1 使用单个 Habitat 实例，R007 为正式队列首例。技术中断独立尝试一次。单个本机 Responses 转接进程使用独立环回端口，退出时清理。GPU 0 服务常驻。

启动命令为 `python3 -Bu scripts/run_rxr_local_qwen55.py launch`。[冻结清单与源码哈希](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_qwen55_gpu0_01/manifest.json) · [实时配对评分](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_qwen55_gpu0_01/status.json) · [输出目录](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_qwen55_gpu0_01/)。

## 取消记录

已按用户要求取消。R007 于 F117 停止，已执行 41 个移动动作；其余 54 条未启动。技术跳过 0 条。Qwen 与配对原版的 SR、平均 SPL 均为“暂无，已评分 0 条”。GPU 0 模型继续常驻。
