# C19、C23 简化提示词偏航复评

复用[上一版](../run_20261201_prefix_segment_c19_c23_01/README.md)的模型、轨迹、取图与输出约束。以第一张图和最后一张图说明区间端点，发送原指令和本轮轨迹上一节点已完成的原文前缀，起始为空。本段对应的指令仅作为输出。沿用 GPU 1 Qwen3.8-27B-FP8、temperature 0、推理 seed 2、关闭 thinking，Habitat seed 100。每段均匀取至多八张前视图，终止帧为 C19 F131 和 C23 F55，首次偏航结束本例。节点识别使用先前冻结的保留前帧版结果。实际提示词见[英文原文](prompt_en.txt)。运行目录以 plan.json 记录 Git 基线、节点及源码哈希。

启动命令为 `python3 -Bm experiments.deviation_progress.rxr30_v006.run_20261201_simple_segment_c19_c23_01.run`。[输出目录](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_simple_segment_c19_c23_01/)。

## 完成结果

C19、C23 两条轨迹均完成，含终止帧的 12 次评审全部输出“未偏航”。对照已有 Codex 离线归因，两例均漏报；上版同为两例漏报。技术跳过 0 条。当前版与配对原版的导航 SR、平均 SPL 均暂无，已评分 0 条。

| 案例 | 区间 | 累计进度 | 本段对应指令原文 | 本次（秒） | 上版（秒） |
| --- | --- | --- | --- | ---: | ---: |
| C19 | F0→F11 | 推进 | Start walking in between the white couch and the sofa. | 4.51 | 6.48 |
| C19 | F11→F24 | 持平 | Walk straight and enter into the kitchen. | 4.03 | 4.70 |
| C19 | F24→F62 | 推进 | Walk straight and enter into the kitchen. | 4.43 | 8.60 |
| C19 | F62→F68 | 持平 | After you enter the kitchen door take a right turn and there is a other door start walking into that door and you will come across the another door, walk straight passing all the doors till you reach the end. | 6.10 | 7.51 |
| C19 | F68→F98 | 推进 | After taking left take a another left there is a wash room enter into that and stand in front of the mirror and that is the end point. | 8.87 | 8.81 |
| C19 | F98→F119 | 持平 | After taking left take a another left there is a wash room enter into that and stand in front of the mirror and that is the end point. | 8.90 | 10.72 |
| C19 | F119→F131 | 持平 | After taking left take a another left there is a wash room enter into that and stand in front of the mirror and that is the end point. | 8.93 | 10.70 |
| C23 | F0→F5 | 推进 | Turn left, you could see three arches. | 3.63 | 4.20 |
| C23 | F5→F8 | 推进 | Walk into the middle arch. | 3.48 | 3.72 |
| C23 | F8→F17 | 持平 | Again turn left and walk towards the dining table. | 4.07 | 4.84 |
| C23 | F17→F24 | 持平 | Again turn left and walk towards the dining table. | 4.06 | 5.25 |
| C23 | F24→F55 | 推进 | Walk forward towards the cabinet behind the table. Stand near the curtain beside the cabinet. | 4.98 | 5.60 |

整批墙钟 66.62 秒，上版 81.45 秒。新区间端到端均值 5.50 秒，上版 6.76 秒。C19 七次调用的案例墙钟为 45.79 秒，C23 五次为 20.26 秒。

C19 的归因是 F101 漏左转、F109 确认；模型早在 F98 就认定已在小窗处左转，直至 F131 仍把进入洗手间列为当前段任务。C23 的归因是 F30 选错拱门、F43 确认；到 F8 模型已将走过中间拱门计作完成，到 F55 仍未报警。

[C19 逐次原答](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_simple_segment_c19_c23_01/C19/calls.jsonl) · [C23 逐次原答](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_simple_segment_c19_c23_01/C23/calls.jsonl)。

[简化版结果回放](http://134.175.18.101/vln/rxr30_progress_simple_segment_20261201_01/index.html) · [可视化记录](exports/simple_01/README.md)。
