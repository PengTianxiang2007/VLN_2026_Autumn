# RxR30 全英文偏航判定规则对照

在同批 30 条失败轨迹上比较[无规则](no_rules.txt)和[有规则](with_rules.txt)提示词。两者均使用 OFF_ROUTE / ON_ROUTE，未偏航时第二行输出末帧已完成的原文前缀。新增两条规则分别判断实际选择的支路，以及子任务是否已经完成。模型权重、约束解码、温度 0、推理 seed 2、原始轨迹 Habitat seed 100 相同。复用有效节点和终止帧，每段最多 8 张图，每版独立维护进度并于首次报警停止。奇数 case 使用 GPU 0，偶数使用 GPU 1，配对运行次序交替。两路复用常驻 Qwen。

启动命令为 `python3 -Bu -m experiments.deviation_progress.rxr30_v006.run_20261201_action_rules_pair30_01.run`。输出为 `outputs/deviation_progress/rxr30_v006/run_20261201_action_rules_pair30_01/`，两组分目录保存逐次回答、输入帧与用时，各组 summary.json 及批次 summary.json 在完成时生成。plan.json 保存运行版本、哈希和样本清单。

## 完成结果

无规则版完成 30/30 条，14 条报警，其中 1 条首段报警，技术跳过 0 条；有规则版完成 30/30 条，12 条报警，其中 1 条首段报警，技术跳过 0 条。两版共同报警 11 条。总耗时 691.63 秒。
