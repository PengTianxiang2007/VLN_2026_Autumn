# Codex + DeepSeek Flash 同五例并行接管

与[上一轮独立 harness](../run_20261202_deepseek_highspl5_01/README.md)逐例比较。沿用 R383、R393、R109、R311、R165 及其冻结的原始 prompt、历史 RGB、Qwen 报警帧、有效节点和剩余移动预算 300，Habitat seed 100。五例是按历史 Astra medium 高 SPL 选择的样本。

使用历史 RxR 的 checkpoint recovery worker、机器人 MCP、Codex exec --no-daemon 和用户指定的 codex-deepseek/home，模型 deepseek-flash。DeepSeek 走原有 Codex 直调 MCP 配置，每个 step 执行一个原生动作并返回相机图像。每例独立 Codex 会话、Habitat 进程和输出目录，GPU 1 同时运行五例。

```bash
python3 experiments/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_highspl5_01/run.py \
  --rxr-root /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn \
  --gpu 1 --output outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_highspl5_01
```

已在 GPU 1 并行启动五个独立 Habitat/Codex 会话，均已在报警帧接管并执行 DeepSeek 决定的原生移动动作。首次确认时两组的配对 SR 与平均 SPL 均暂无，已评分 0 条。启动清单见 [workers.json](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_highspl5_01/workers.json)，程序在全部 worker 退出后写入同目录 summary.json。运行源码、Git 提交与哈希见 manifest.json，各例保存 plan.json、prompt.txt、checkpoings.json、原始工具日志和 Habitat 评分。

首条正式评分为 R393，接管移动 8 步后主动停止，距目标 0.56 米。当前 Codex + DeepSeek 与同 seed 原版均为 SR 1/1（100%）、平均 SPL 1.0000；其余四例在运行。上一轮独立 harness 的 DeepSeek 在 R393 移动 40 步，距目标 3.96 米时停止，SPL 为 0。
