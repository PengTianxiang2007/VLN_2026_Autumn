# RxR · Sol high 完整检测、不指定回退点

2026-11-27，30 个相同 episode。直接读取 run_20261127_02_sol_high 的离线完整检测结果；首次报警后从同一评审父会话独立分叉，按同一可用帧复位，从登记位姿执行 recovery。分支提示词沿用 Astra 的 plain 组，仅要求完成原指令。未报警沿用原版成绩。模型 gpt-6.2-sol、high、7892、原生 seed 100、240 个前进或转向动作。双卡各 15 个工作进程，同一场景分配在同一卡。通过 RXR30_PLAIN_SOL_HIGH=1 python3 scripts/run_rxr30_ablation.py launch 启动。manifest.json 保存冻结输入和源检测清单哈希，同名 outputs 目录保存独立的控制分支、动作、正式评分与 summary.json。
