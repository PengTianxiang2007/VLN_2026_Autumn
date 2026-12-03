# C14 第 84–94 帧在原 9 节点图库上的识别

已完成 22 次识别。按原有稳定排序，两版在 9/11 帧返回同一节点，其中 8 帧为 P05，第 91 帧为 P06。第 85 帧的 Base 在 P04 与 P05 精确并列（0.8329187631607056），两节点命中的 PNG 字节相同，按图库顺序返回 P04；Large 选 P05。第 92 帧的 Base 选 P06（0.7288），Large 选 P05（0.7646）。每帧端到端耗时中位数分别为 Base 16.81 ms 和 Large 20.64 ms。

[逐帧预测与耗时](../../../../outputs/crossing_exploration/rxr/run_20261130_11_c14_f84_f94/predictions.csv) · [全部九个节点的分数](../../../../outputs/crossing_exploration/rxr/run_20261130_11_c14_f84_f94/node_scores.csv) · [全部参考图排名](../../../../outputs/crossing_exploration/rxr/run_20261130_11_c14_f84_f94/ranking.csv)。

按 C04 同口径，将 P84–P94 解释为冻结离线轨迹的原始帧号 84 至 94，两端均包含。C14 是场景 `zsNo4HB9uLZ` 的 episode 7076，原导航 Habitat seed 100，无随机抽帧。Base 和 Large 各自用 BF16 单张编码，查询原 9 节点的 260 张归档图。每个节点取其参考图的最高余弦相似度，逐帧独立选分数最高节点，无置信阈值或时序平滑。每版预热 5 次，记录每张图从读 PNG 到获得完整排名的耗时。

Git 基线 `ba9159f19ec19f688b71a63503e47a98e377c550`，运行脚本快照存于输出的 `run.py`。使用[原图库](../run_20261130_07_dinov3_bf16/README.md)、[既有单帧检索实现](../run_20261130_08_single_query/README.md)与[C04 的逐帧入口](../run_20261130_10_c04_f20_f28/run.py)。

```bash
CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu \
  experiments/crossing_exploration/rxr/run_20261130_10_c04_f20_f28/run.py \
  --episode 7076 --case 14 --frames 84 94 --output-run run_20261130_11_c14_f84_f94
```
