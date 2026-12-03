# RxR 随机 300 条录制中已完成的 152 条，Qwen 无规则版偏航评审

清单冻结于 2026-12-01T12:59:48.539701+00:00。取本次查询时 GPU 1 已经完成的 152 条原版导航，按该批原始清单编号 N001–N300 匹配 episode ID。[冻结清单](selection.json) 保存原录制路径、终止帧和原版成绩。本批原版 SR 72/152（47.4%），平均 SPL 0.3525。导航样本 seed 20261201，Habitat seed 100。

沿用[上一批 180 条](../run_20261201_remaining180_action_rules_gpu0_01/README.md)的无规则流程，每六帧选点，独立双图去重（same 保留前点），追加终止节点。每段均匀取至多八帧，输入原指令和此前已完成的指令前缀，首次 OFF_ROUTE 时结束该例。使用 GPU 0 常驻 Qwen3.8-27B-FP8，两个工作线程，推理 seed 2，温度 0。按原成功、原失败分别统计报警，技术跳过单列。

启动命令为 `python3 -Bu -m experiments.deviation_progress.rxr30_v006.run_20261201_rgb300_completed_no_rules_gpu0_01.run`。同名 outputs 目录的 plan.json 记录版本和源码指纹，nodes/ 和 no_rules/ 保存选择、去重、分段原答及耗时。status.json 和 summary.json 记录运行状态和最终结果。

2026-12-01T14:18:09+00:00 已暂停于 109/152，GPU 0 的评审、Qwen API 及引擎暂停并保留显存。原成功报警 13/45，原失败报警 29/64，技术跳过 0 条。

2026-12-01T14:33:52+00:00 两例在线试跑复用 GPU 0 常驻 Qwen 服务，原离线评审仍暂停在 109/152。
