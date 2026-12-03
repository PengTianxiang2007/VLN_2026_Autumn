# RxR 回退点图像的 DINOv3 Base 与 Large 编码

已完成。正式 CSV 包含 520 条逐图实测记录。两版各有 260 个唯一图像路径，同一行号对应同一张图，全部向量通过单位范数校验。

| 模型 | 向量矩阵 | 前向均值 / P50 / P95（ms） | 端到端均值 / P50 / P95（ms） |
|---|---|---|---|
| ViT-B/16 | 260 × 768 | 4.48 / 4.59 / 5.51 | 17.26 / 16.72 / 20.90 |
| ViT-L/16 | 260 × 1024 | 6.51 / 6.05 / 8.78 | 16.00 / 15.06 / 20.79 |

Large 前向均值比 Base 高 2.03 毫秒。此次 Large 的读取与解码均值为 7.07 毫秒（Base 为 8.73），归一化与回传均值为 0.58 毫秒（Base 为 2.29）。

[Base 向量](../../../../outputs/crossing_exploration/rxr/run_20261130_07_dinov3_bf16/base.npy) · [Large 向量](../../../../outputs/crossing_exploration/rxr/run_20261130_07_dinov3_bf16/large.npy) · [逐图耗时 CSV](../../../../outputs/crossing_exploration/rxr/run_20261130_07_dinov3_bf16/per_image_timings.csv) · [运行与统计摘要](../../../../outputs/crossing_exploration/rxr/run_20261130_07_dinov3_bf16/summary.json)。CSV 的 `row` 是各模型矩阵从 0 开始的行号，`image_path` 相对源归档根目录。

场景为 `zsNo4HB9uLZ`。复用[自由探索归档](../run_20261130_05_xhigh/README.md)中 9 个回退点的 260 张 PNG，包括 67 张中心全景方向图、70 张支路接近图、123 张不同站位图。按归档路径逐张读取，同一索引顺序用于两版模型。本步骤无随机采样。工作树基准为 `ba9159f19ec19f688b71a63503e47a98e377c550`，未提交的实际编码入口保存在输出的 `encoder.py` 中。

## 协议

[首次 FP16 运行](../run_20261130_06_dinov3_encoding/README.md)在 Large 的向量校验阶段退出。本批次两版统一采用 BF16 前向。按本地权重自带配置将 RGB 缩放为 224×224 并标准化，取最后一层 CLS，转 FP32 后做 L2 归一化并保存。

两版模型在共享 RTX 4090（GPU 1）串行运行，batch size 为 1。每个模型使用索引第一张图预热五次，再从第一张开始正式计时。逐图 CSV 以毫秒列出读盘和 PNG 解码、CPU 预处理、主机到 GPU 的传输及精度转换、模型前向、CLS 归一化与 CPU 回传，以及上述阶段的实测总耗时。GPU 各阶段边界同步。模型加载、预热和结果写盘均在逐图计时区间之外。共享 GPU 负载及操作系统文件缓存会影响数值。

## 启动命令

```bash
CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu scripts/encode_rxr_crossing_images.py \
  --source outputs/crossing_exploration/rxr/run_20261130_05_xhigh \
  --output outputs/crossing_exploration/rxr/run_20261130_07_dinov3_bf16
```
