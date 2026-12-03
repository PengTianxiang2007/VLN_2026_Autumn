# 单张 RxR 离线图像与 260 张回退点图像匹配

已完成。两版排名第一的都是 P02 支路 1 的接近观测，Base 对应 `0005_approach/V0.png`（余弦 0.8642），Large 对应 `0006_approach/V0.png`（余弦 0.8991）。这是一张查询图的检索结果。

| 模型 | 读图至查询向量 P50 | 260 项打分与排序 P50 | 端到端 P50 | 端到端 P95 |
|---|---:|---:|---:|---:|
| ViT-B/16 | 16.688 ms | 0.051 ms | 16.741 ms | 17.596 ms |
| ViT-L/16 | 21.513 ms | 0.082 ms | 21.592 ms | 24.269 ms |

[完整逐图排名](../../../../outputs/crossing_exploration/rxr/run_20261130_08_single_query/ranking.csv) · [逐次耗时](../../../../outputs/crossing_exploration/rxr/run_20261130_08_single_query/timings.csv) · [汇总](../../../../outputs/crossing_exploration/rxr/run_20261130_08_single_query/summary.json)。

从 30 条失败轨迹的冻结数据集按 `dataset/index.json` 的 episode 顺序与各自帧顺序，合并场景 `zsNo4HB9uLZ` 的 4 条轨迹，共 423 帧。用 Python `random.Random(2).choice` 均匀抽到 C04 / episode 6858 的第 28 帧。该 PNG 的 SHA256 为 `0908a9a9efc5be8816a87e762dc1c36f072b825c2de40bd4b5cbf06719359c12`，与冻结清单一致。

分别沿用[两版 DINOv3 归档向量和编码协议](../run_20261130_07_dinov3_bf16/README.md)，在共享 GPU 1 上编码查询帧，在 CPU 上用预加载的 FP32 矩阵与单位查询向量作点积，随后对全部 260 个余弦相似度降序排列。每版预热 5 次，同一张图正式运行 30 次，每次重新读取 PNG、编码、打分、排序。端到端计时截至得到完整排名；模型和向量库的加载与输出写盘在计时区间之外。基线提交 `ba9159f19ec19f688b71a63503e47a98e377c550`，实际运行使用的两份脚本随输出保存。

```bash
CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1 \
  /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu scripts/match_rxr_crossing_image.py \
  --query /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/outputs/reproduction/streamvln_rxr/run_20261123_01/capture/zsNo4HB9uLZ/6858/attempt_krd00ith/0028.png \
  --bank outputs/crossing_exploration/rxr/run_20261130_07_dinov3_bf16 \
  --output outputs/crossing_exploration/rxr/run_20261130_08_single_query
```
