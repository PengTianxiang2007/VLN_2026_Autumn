# GPU 1 Qwen 对四条 RxR 轨迹的节点区间偏航评审

场景 `zsNo4HB9uLZ`。C04/6858、C14/7076、C22/3237、C24/10243 使用原导航 seed 100 的 423 帧。采用[已准备的 Base 管线](../run_20261130_16_base_deviation_pipeline/README.md)，复用 121 张八节点图库的 Base 分数。连续两帧命中同一节点且均严格大于 0.8 才确认到达。每段含端点均匀取八帧，传入原指令、节点支路地图和上次通过评审的语义进度，首次报警后停止该轨迹的评审。

GPU 1 已有 Qwen3.8-27B-FP8 服务，服务名 `route53-qwen27b`，关闭思考，温度 0，评审 seed 2，最多输出 96 个 token。Git 基线 `ba9159f19ec19f688b71a63503e47a98e377c550`。这是对原版失败样本的离线判断，无导航干预。

```bash
python3 -Bu scripts/run_rxr_node_deviation.py review --output outputs/crossing_exploration/rxr/run_20261130_17_base_qwen_four_cases --endpoint http://127.0.0.1:49049/v1 --review-model route53-qwen27b
```

## 完成结果

4 条轨迹的 7 次评审全部返回未偏航，其中 4 次为起点到首节点，3 次为两真实节点之间的判断。逐段核对每次请求的八个帧号和从上一段传入的原始进度，均与实际应答对应。所有 case 在最后一次到达节点后仍有未触发评审的尾段。

| Case | 帧 | 到达区间 | 模型返回的 A 支路 | 语义进度（译） | 耗时（秒） |
| --- | ---: | --- | --- | --- | ---: |
| C04 | 28 | START → P02 | — | 已直行经过左侧画像，并右转到卧室门口 | 4.369 |
| C14 | 31 | START → P02 | — | 已到世界地图书桌旁的地毯边 | 2.121 |
| C14 | 41 | P02 → P03 | B5 | 已到世界地图书桌旁的地毯边 | 2.276 |
| C14 | 86 | P03 → P05 | B2 | 已在厨房经过微波炉和炉灶 | 2.195 |
| C22 | 39 | START → P02 | — | 已到有世界地图和书桌的书房 | 2.104 |
| C24 | 31 | START → P03 | — | 已到相框对面的敞门并进入房间 | 2.224 |
| C24 | 74 | P03 → P05 | B2 | 已到相框对面的敞门并进入房间 | 2.383 |

评审调用含组包、请求与回复，7 次平均 2.525 秒、中位 2.224 秒；3 个节点间区间平均 2.285 秒。复用已冻结的 Base 匹配，不计入编码时间。四条轨迹未触发任何偏航报警。没有逐段偏航真值或本轮配对导航评分。

[原始英文进度与逐段结论](../../../../outputs/crossing_exploration/rxr/run_20261130_17_base_qwen_four_cases/results.json) · [分例请求、回复及耗时](../../../../outputs/crossing_exploration/rxr/run_20261130_17_base_qwen_four_cases/) · [源码快照](../../../../outputs/crossing_exploration/rxr/run_20261130_17_base_qwen_four_cases/source/)
