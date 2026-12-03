# 用新版路口图集识别同场景四条失败轨迹的所有观测

[四条轨迹的交互回放](http://134.175.18.101/vln/rxr_zsNo4HB9uLZ_junction_matches_replay_20261130_01/index.html) · [离线文件和发布记录](exports/replay_20261130_01/README.md)。

已完成 423 帧、846 次识别。两版选中相同节点的帧数为 C04 64/100，C14 58/109，C22 41/96，C24 73/118，合计 236/423（55.8%）。该比例描述模型间一致性。单帧端到端耗时中位数为 Base 16.75 ms、Large 20.96 ms。

[全部逐帧匹配](../../../../outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/matches.csv)每行对应一个 case、episode 和原始帧号，包含两个模型的节点、余弦分数、次名节点与分差、命中参考图和耗时。[八个节点的逐帧分数](../../../../outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/node_scores.csv)每行对应一帧和一个模型。分 case 文件为 [C04](../../../../outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/C04.csv)、[C14](../../../../outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/C14.csv)、[C22](../../../../outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/C22.csv) 和 [C24](../../../../outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/C24.csv)。

场景 `zsNo4HB9uLZ`。参考集为[新版多支路同框图集](../run_20261130_09_junction/README.md)的 8 个节点、33 张原始前视 PNG。离线观测取自 RxR 30 条失败轨迹的冻结数据集，包含同场景所有 case 和所有已存帧（含初始及终止）。原导航 Habitat seed 100，此次匹配无随机抽样。

沿用单图识别协议。Base 和 Large 分别编码图库与查询图，输入使用本地模型的 224×224 预处理，BF16 前向、最终层 CLS、FP32 L2 归一化。每帧与同一模型的全部 33 张图比较余弦相似度，节点得分取该节点参考图的最高分。各模型独立返回最高分图所属节点；同分按图库索引先后排序。此处每帧强制选一个最相似节点，没有拒识阈值、时序平滑或真实位置监督。每版预热 5 次，正式逐图计时从读 PNG 到得到参考图排名。

Git 基线为 `ba9159f19ec19f688b71a63503e47a98e377c550`，实际运行入口和调用的编码、匹配源码保存在输出中。GPU 1 上离线执行，下列命令使用既有 `/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python`，设置 `CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1`。

```bash
python -Bu scripts/encode_rxr_crossing_images.py \
  --source outputs/crossing_exploration/rxr/run_20261130_09_junction \
  --output outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/bank
python -Bu experiments/crossing_exploration/rxr/run_20261130_12_junction_four_cases/run.py
```
