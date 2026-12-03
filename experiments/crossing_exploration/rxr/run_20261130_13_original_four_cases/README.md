# 原版 260 张图库与四条 RxR 失败轨迹的逐帧匹配及回放

[打开四条轨迹的原版图库匹配回放](http://134.175.18.101/vln/rxr_zsNo4HB9uLZ_original_matches_replay_20261130_01/index.html)。

已完成 423 帧、846 次判定。Base 与 Large 选中同一节点的帧数分别为 C04 84/100、C14 83/109、C22 76/96、C24 90/118，合计 333/423（78.7%）。实测单帧判定的算术平均耗时为 Base 16.91 ms、Large 20.70 ms。逐帧核对，两版图库运行的 case、帧号、原始图像路径完全相同。两模型一致率仅描述各图库内部的预测一致程度。

[逐帧匹配与耗时](../../../../outputs/crossing_exploration/rxr/run_20261130_13_original_four_cases/matches.csv) · [全部 9 个节点的分数](../../../../outputs/crossing_exploration/rxr/run_20261130_13_original_four_cases/node_scores.csv) · [回放导出记录](exports/replay_20261130_01/README.md)。

使用[原版 9 节点、260 张图库的冻结 BF16 向量](../run_20261130_07_dinov3_bf16/README.md)。与[新版图库运行](../run_20261130_12_junction_four_cases/README.md)使用完全相同的 C04、C14、C22、C24 四条轨迹（episode 6858、7076、3237、10243）的 423 张原始前视 PNG，含初始和终止观测。原导航 Habitat seed 100。Base 和 Large 分别重新逐帧前向，对 L2 归一化 CLS 向量计算余弦相似度，每个节点取所属参考照片的最高分。每帧取排名第一的节点，同分按图库索引稳定排序，无拒识阈值或时序平滑。GPU 1，每版预热 5 次，读 PNG 到完整排名的实测时间包括编码与检索。

Git 基准 `ba9159f19ec19f688b71a63503e47a98e377c550`，本批次保存实际运行的匹配源码快照。仓库根目录启动命令如下。

```bash
CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu \
  experiments/crossing_exploration/rxr/run_20261130_12_junction_four_cases/run.py \
  --bank outputs/crossing_exploration/rxr/run_20261130_07_dinov3_bf16 \
  --output outputs/crossing_exploration/rxr/run_20261130_13_original_four_cases \
  --catalog-sha256 217240c65d02bc2425fcbb182a7483ef1141feea1b07d9682253a65fec477593
```
