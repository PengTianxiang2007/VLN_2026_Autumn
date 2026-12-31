# 按任务隔离 StreamVLN 提示词随机状态的 V3-B

2026-12-31 02:19 UTC · [R2R 配对评测](run_20261230_v3b_r2r300_01/README.md)完成 600 对。StreamVLN 成功率提高 9 个百分点，ASENA 提高 7 个百分点。两组均无技术中断。

本分支继承[暂定版](../api_branch_v001/README.md)的恢复流程。StreamVLN 的提示词选择使用逐任务随机序列。原版与恢复版共用 seed 和任务 ID，切换 worker 时按任务传递状态。

[首批 R2R-300 配对实验](run_20261230_v3b_r2r300_01/README.md)
