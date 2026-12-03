# RxR Base 回退点偏航识别管线

本次交付为流程准备。场景 `zsNo4HB9uLZ`，沿用八节点 121 张图库和四条原导航失败轨迹 C04、C14、C22、C24 的 423 帧，原导航 seed 100。准备模式只读已冻结的 Base 单帧分数。Git 基线为 `ba9159f19ec19f688b71a63503e47a98e377c550`。

- DINOv3 ViT-B/16 输出每帧最高分节点。只有相邻两帧均命中同一节点且余弦分数均严格大于 0.8，才在第二帧确认到达。当前节点持续命中只记一次；确认另一个节点后，才允许再次到达原节点。
- 两个确认帧之间含端点均匀取八个时刻，取最近整数帧。区间少于八个不同帧时保留八个时刻槽位，明确标记重复帧号。最后一个节点之后的尾段等下一次确认才触发。
- 导航起点用 `START` 标记。首次确认真实节点时评审从 F0 到该点的八张观测，判为未偏航才建立该节点的语义进度。之后每次输入原始完整指令、八节点三十支路地图 JSON、A/B 节点、A 的上次已确认语义进度及按时间排列的八张观测。地图保留节点代表站位、地标与原始支路描述。图库没有标注支路连到哪一节点的完整边表。
- 英文提示词要求偏航时只输出 `偏航`，本条判断链随即停止。未偏航时输出 `未偏航|A的支路编号|B的语义进度`。对 START 首段仅返回 `未偏航|首节点的语义进度`。分支编号以 A 的地图条目为准。进度记录到达 B 时最后完成的指令动作和地标，和完整指令联合使用。无效响应不推进进度。

在仓库根目录执行准备命令，输出目录使用新路径：

```bash
python3 -B scripts/run_rxr_node_deviation.py prepare --output outputs/crossing_exploration/rxr/run_20261130_16_base_deviation_pipeline
```

正式评审入口为 `review --output <新目录> --endpoint <本地评审服务的/v1地址>`，可以使用 `--review-model` 指定该 vLLM 服务的模型名称。默认复用冻结的 Base 匹配分数；传入 `--encode-rgb` 时在有 CUDA 的已有 DINO 环境中按帧重新编码，每条轨迹在首次偏航后停止评审。真实视觉评审请求和应答写入单独输出目录。

[触发与进度状态](../../../../core/rxr_node_deviation.py) · [准备和正式评审入口](../../../../scripts/run_rxr_node_deviation.py) · [英文评审提示词](../../../../core/rxr_node_deviation_en.txt)

## 准备结果

423 帧的 Base 分数共触发 7 次到达，对应 4 个首段、3 个真实节点间区间。四条轨迹从起点开始分别为 C04：F28/P02；C14：F31/P02 → F41/P03 → F86/P05；C22：F39/P02；C24：F31/P03 → F74/P05。正式评审若提前判为偏航，后面的预列区间不再提交。此次准备未调用视觉评审模型。

[本轮八节点三十支路地图](../../../../outputs/crossing_exploration/rxr/run_20261130_16_base_deviation_pipeline/node_map.json) · [各次到达和八个采样帧号](../../../../outputs/crossing_exploration/rxr/run_20261130_16_base_deviation_pipeline/arrival_plan.json) · [本次源码快照](../../../../outputs/crossing_exploration/rxr/run_20261130_16_base_deviation_pipeline/source/)

定向 CPU 检查通过，覆盖阈值等于 0.8、相邻帧、不同节点、重复到达、八帧采样、首次进度建立、非法支路、进度传递和偏航停止。真实模型判断与端到端延迟留待正式评审。
