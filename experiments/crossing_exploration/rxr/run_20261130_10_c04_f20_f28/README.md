# C04 F20–F28 在原 9 节点图库上的逐帧识别

已完成 18 次逐帧识别。两版在 8/9 帧选中同一节点，F20–F24 均为 P01，F26–F28 均为 P02。F25 的 Base 选 P01（0.8095），次名 P02（0.8028）；Large 选 P02（0.7869），次名 P01（0.7326）。这些分数是与节点内参考图的最高余弦相似度。

[逐帧预测与耗时](../../../../outputs/crossing_exploration/rxr/run_20261130_10_c04_f20_f28/predictions.csv) · [所有节点的分数](../../../../outputs/crossing_exploration/rxr/run_20261130_10_c04_f20_f28/node_scores.csv) · [全部参考图排名](../../../../outputs/crossing_exploration/rxr/run_20261130_10_c04_f20_f28/ranking.csv)。

场景 `zsNo4HB9uLZ`，episode 6858，原版 Habitat seed 100。按冻结的 30-case 离线清单读取编号 20 至 28 的九张前视 PNG 并核对哈希。分别使用[原图库的 Base、Large BF16 编码](../run_20261130_07_dinov3_bf16/README.md)和[既有单帧检索实现](../run_20261130_08_single_query/README.md)。每张查询图与对应模型图库的 260 张图比较余弦相似度，取最高分参考图所属节点。逐帧独立判断，无阈值，无时序平滑。次名指得分最高的另一个节点。预热 5 次后每帧单独计时一次，记录从读图到完整参考图排名的耗时。

本轮复用既有数据，无随机抽样。Git 基线 `ba9159f19ec19f688b71a63503e47a98e377c550`；实际入口随输出保存，调用的匹配与编码代码取自上次单帧识别的冻结脚本。

```bash
CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu \
  experiments/crossing_exploration/rxr/run_20261130_10_c04_f20_f28/run.py
```
