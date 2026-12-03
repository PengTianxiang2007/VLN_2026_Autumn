# RxR 剩余轨迹中抽取 180 条，GPU 0 单卡双工作线程

[RxR 380 条无规则版中随机 20 条报警回放](exports/no_rules_alarm20_380_01/README.md)已发布，含 17 条原版失败与 3 条原版成功。

在原始 389 条有效轨迹内剔除已冻结的 200 条，从剩余 189 条按数字 episode ID 排序，以 seed 20261202 等概率无放回抽 180 条，编号 R201–R380。此前其他试验的曝光、原始成败均不用于筛选。[冻结清单](selection.json) 同时记录剩余 9 个 ID。此批原版 SR 112/180（62.22%），平均 SPL 0.5274。

两版共用当前六帧选点、去重保留前点及追加终止帧的协议，各自累计进度，首次报警结束该版该例。工作线程分别处理交错样本，两线程的全部选点、去重、无规则与有规则评审均发送到 GPU 0 上同一常驻 Qwen 端口。沿用前序冻结的全英文提示词、模型、推理 seed 2、原轨迹 Habitat seed 100；不重跑导航。仅在前序 200 条结束后才开始推理。GPU 0 在任务完成后保留。

启动命令为 `python3 -Bu -m experiments.deviation_progress.rxr30_v006.run_20261201_remaining180_action_rules_gpu0_01.run`。同名 outputs 目录中的 status.json、各 case 的节点记录与两版 result.json 为实际状态，完成后生成 summary.json 及两版汇总。版本及源码哈希见输出 plan.json。

## 本批最终结果

两版均完成 180/180。原来成功的 112 条中，无规则版报警 21 条（18.8%），有规则版报警 23 条（20.5%）。原来失败的 68 条中，无规则版报警 38 条（55.9%），有规则版报警 32 条（47.1%）。以上统计限本批 180 条，结果见[运行摘要](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_remaining180_action_rules_gpu0_01/summary.json)。
