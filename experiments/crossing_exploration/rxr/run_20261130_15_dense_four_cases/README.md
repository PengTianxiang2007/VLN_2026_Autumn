# RxR 八节点 121 张图库与四条失败轨迹的逐帧匹配

[四条轨迹的在线回放](http://134.175.18.101/vln/rxr_zsNo4HB9uLZ_dense_matches_replay_20261130_01/index.html) · [离线回放与发布记录](exports/replay_20261130_01/README.md)。

使用[路口内多站位、多角度采集](../run_20261130_14_dense_junction/README.md)停止时的最终索引（8 个节点、121 张原始前视 PNG）。节点编号沿用[33 张图库](../run_20261130_12_junction_four_cases/README.md)。观测为 C04/6858、C14/7076、C22/3237、C24/10243 四条原版失败轨迹的 423 帧，包括初始和终止观测。原导航 Habitat seed 100，离线匹配没有随机抽帧。

沿用 DINOv3 ViT-B/16 和 ViT-L/16 的本地 224×224 预处理、BF16 前向、FP32 单位 CLS 向量和 batch size 1。各帧独立对同模型 121 张照片计算余弦相似度，取每节点的最高分，并以最佳参考图所属节点作为预测。并列时沿用原图库行序，每帧均给预测，无拒识阈值或时序平滑。两个模型各预热五次。逐帧端到端计时从读 PNG 至完成全图库排序。

Git 基线 `ba9159f19ec19f688b71a63503e47a98e377c550`，实际建库与检索源码随输出冻结。本次使用启动时空闲的 GPU 0（RTX 4090）；之前两轮匹配使用共享 GPU 1。复现命令如下。

```bash
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
rxr_python=/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python
rxr_out=outputs/crossing_exploration/rxr/run_20261130_15_dense_four_cases
"$rxr_python" -Bu scripts/encode_rxr_crossing_images.py \
  --source outputs/crossing_exploration/rxr/run_20261130_14_dense_junction \
  --output "$rxr_out/bank" &&
"$rxr_python" -Bu experiments/crossing_exploration/rxr/run_20261130_12_junction_four_cases/run.py \
  --bank "$rxr_out/bank" --output "$rxr_out" \
  --catalog-sha256 896c54da505ea61d8ec70776636e3400f6ecadf55129ebf15bbe4c91b690f3e2
```

## 完成结果

已核对 423 帧与前两轮的 case、episode、帧号和图像路径逐条对应。每个模型各产生 423 条预测，逐帧预测节点的分数均等于该帧八个节点的最高分。

| Case | 帧数 | Base 与 Large 选中同一节点 | 一致率 |
| --- | ---: | ---: | ---: |
| C04 | 100 | 81 | 81.0% |
| C14 | 109 | 61 | 56.0% |
| C22 | 96 | 73 | 76.0% |
| C24 | 118 | 89 | 75.4% |
| 合计 | 423 | 304 | 71.9% |

单帧端到端耗时，Base 平均 14.409 ms、中位数 13.933 ms，Large 平均 17.844 ms、中位数 16.864 ms。相同八节点的 33 张图库共有 236 帧两模型一致，本轮增加 68 帧。此次未对照逐帧节点真值，一致率仅衡量两个模型的预测是否相同。

[逐帧预测、参考图与耗时](../../../../outputs/crossing_exploration/rxr/run_20261130_15_dense_four_cases/matches.csv) · [每帧的八节点余弦分数](../../../../outputs/crossing_exploration/rxr/run_20261130_15_dense_four_cases/node_scores.csv)
