# C19、C23 偏航复评 · 累计完成进度与本段对应指令

GPU 1 单并发，Qwen3.8-27B-FP8，temperature 0、推理 seed 2、关闭 thinking。沿用[上版](../run_20261201_prefix_c19_c23_01/README.md)同两条 RxR 原版失败轨迹（Habitat seed 100）、已保留节点和终止帧，每段均匀取至多 8 张前视图。以 F0 和空进度起步，C19 最后一个节点为 F131，C23 为 F55，首次偏航结束该轨迹的评审。

每段重新调用模型。输入仅含完整原始指令、**本次运行**在 A 已确认的累计前缀及 A→B 画面。未偏航时返回截至 B 已完成的累计原文前缀，以及这一段所执行的一条或多条连续指令的原文，包含仍在进行的动作。本段摘录不传给下一轮。偏航时只返回“偏航”。记录逐次原答、图像哈希、请求与端到端耗时，对照上一版有效运行。

启动命令为 `python3 -Bm experiments.deviation_progress.rxr30_v006.run_20261201_prefix_segment_c19_c23_01.run`。[英文提示词](prompt_en.txt) · [运行输出](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_prefix_segment_c19_c23_01/)。

## 完成结果

C19、C23 均已评审至实际终止位置，12 次均判为未偏航。对照已有 Codex 离线归因，已知的两次错路都漏报。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条；技术跳过 0 条。

| 案例 | 区间 | 输出 | 累计进度较 A | 本段对应指令（模型原文） | 本次端到端（秒） | 上版（秒） |
| --- | --- | --- | --- | --- | ---: | ---: |
| C19 | F0→F11 | 未偏航 | 推进 | Now you are standing facing towards the windows, turn behind and you can see a sofa, a teapoy in front of you. Start walking in between the white couch and the sofa. | 6.48 | 5.99 |
| C19 | F11→F24 | 未偏航 | 推进 | Walk straight and enter into the kitchen. | 4.70 | 3.54 |
| C19 | F24→F62 | 未偏航 | 推进 | After you enter the kitchen door take a right turn and there is a other door start walking into that door and you will come across the another door, walk straight passing all the doors till you reach the end. | 8.60 | 5.68 |
| C19 | F62→F68 | 未偏航 | 持平 | You can see a wall with a small window from there take a left turn and you can see a walk way. | 7.51 | 5.56 |
| C19 | F68→F98 | 未偏航 | 推进 | You can see a wall with a small window from there take a left turn and you can see a walk way. | 8.81 | 6.87 |
| C19 | F98→F119 | 未偏航 | 推进 | After taking left take a another left there is a wash room enter into that and stand in front of the mirror and that is the end point. | 10.72 | 6.87 |
| C19 | F119→F131 | 未偏航 | 持平 | After taking left take a another left there is a wash room enter into that and stand in front of the mirror and that is the end point. | 10.70 | 6.90 |
| C23 | F0→F5 | 未偏航 | 推进 | Turn left, you could see three arches. Walk into the middle arch. | 4.20 | 2.58 |
| C23 | F5→F8 | 未偏航 | 推进 | Walk into the middle arch. | 3.72 | 2.65 |
| C23 | F8→F17 | 未偏航 | 推进 | Again turn left and walk towards the dining table. | 4.84 | 3.05 |
| C23 | F17→F24 | 未偏航 | 推进 | Walk forward towards the cabinet behind the table. | 5.25 | 3.04 |
| C23 | F24→F55 | 未偏航 | 推进 | Stand near the curtain beside the cabinet. | 5.60 | 3.56 |

整批墙钟 81.45 秒，上版 56.83 秒。单次端到端平均 6.76 秒，上版 4.69 秒。C19 七轮墙钟 57.57 秒，C23 五轮 23.62 秒。时间包含打包图像、请求及返回解析。两次运行的服务预热状态不同，旧版包含模型恢复后的首次有效请求。

C19 在 F62→F68 本段指向有窗墙边左转，累计进度保持在穿过各扇门直到尽头。F119 时新版已把进入洗手间并站到镜子前计入完成，旧版到终点仍停在小窗走道。既有归因在 F101 记录漏左转，F109 确认。C23 两版在 F8 均已把走进中间拱门计入完成，新版在 F55 进一步计入站在柜子旁窗帘附近，旧版停在朝餐桌走。既有归因在 F30 记录选错拱门，F43 确认。

[C19 全部原答、前缀与区间原文](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_prefix_segment_c19_c23_01/C19/calls.jsonl) · [C23 全部原答、前缀与区间原文](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_prefix_segment_c19_c23_01/C23/calls.jsonl)。

[逐节点双字段回放](http://134.175.18.101/vln/rxr30_checkpoint_progress_segment_20261201_01/index.html) · [回放导出记录](exports/segment_01/README.md)。
