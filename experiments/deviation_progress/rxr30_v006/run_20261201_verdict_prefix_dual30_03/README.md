# RxR30 显式偏航判定与累计语义进度

以用户原文版为基础，偏航输出单行“偏航”，未偏航输出第一行“未偏航”，第二行为末帧已经完成的原始指令前缀。首段尚无进度时允许空第二行。下一段仅接收前缀，首次偏航结束该 case。[实际英文 prompt](prompt_en.txt)。

复用相同的 30 个 case、节点与终止帧、每段最多八张图，沿用 Qwen 权重、温度 0、推理 seed 2 和 Habitat seed 100。两卡各 15 条，常驻 Qwen 继续保留。运行命令为 `python3 -Bu -m experiments.deviation_progress.rxr30_v006.run_20261201_verdict_prefix_dual30_03.run`。输出在 `outputs/deviation_progress/rxr30_v006/run_20261201_verdict_prefix_dual30_03/`，包含冻结提示词、源码哈希、逐轮回答和耗时，完成后写 summary.json。

## 完成结果

30/30 条完成，技术跳过 0 条。14 条报警，4 条首段报警（C01、C03、C05、C30），10 条后续报警，16 条到终止帧未报警，其中包括 C19 和 C23。两卡各 15 条，共 135 次区间判断，端到端平均 4.10 秒，墙钟 343.39 秒。报警位置尚未经逐段真值核验。

[本轮 30 条在线回放](http://134.175.18.101/vln/rxr30_verdict_prefix_dual30_20261201_03/index.html) · [离线导出与发布记录](exports/replay_01/README.md)。
