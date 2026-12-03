# RxR 场景 zsNo4HB9uLZ 的 DINOv3 图像编码与单张延迟

输入为[自由探索采集批次](../run_20261130_05_xhigh/README.md)的 9 个回退点、31 条支路和 260 张归档 RGB PNG。按归档路径逐张编码，包含中心全景方向、沿支路接近路口以及路口内不同站位的观测。本步骤复用既有数据，无采样随机种子。此轮于 Large 校验时退出。Base 已保存 260×768 向量，Large 全部 260 次前向已计时，但向量矩阵未通过校验，未保存。对应 CSV 和源码快照保留于本轮输出。[正式 BF16 批次](../run_20261130_07_dinov3_bf16/README.md)单独记录。

## 编码与计时

使用本地 ModelScope 下载的 DINOv3 ViT-B/16 和 ViT-L/16（LVD-1689M），按相同索引顺序在共享 GPU 1 上串行运行。使用各自随权重提供的相同 224×224 RGB 预处理，batch size 为 1，前向为 FP16，取最后一层的 CLS 向量，以 FP32 做 L2 归一化并保存。在同一模型的向量库里可用点积计算余弦相似度。

每个模型先用索引第一张图预热 5 次，预热单列。正式计时对每张图、每个模型重新读原图并独立前向。CSV 时间单位为毫秒，依次记录 PNG 读取与解码、CPU 预处理、传 GPU 并转换精度、模型前向、CLS 归一化并回传 CPU。GPU 各阶段边界同步。总耗时从打开 PNG 至 CPU 向量可用，模型加载、预热及写结果的时间另计。共享 GPU 负载与操作系统文件缓存会影响实测时间。

## 运行

工作树基准提交为 `ba9159f19ec19f688b71a63503e47a98e377c550`，包含既有未提交改动。本次新增入口的实际源码随输出保存为 `encoder.py`。在本工作树根目录执行以下命令。

```bash
CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu outputs/crossing_exploration/rxr/run_20261130_06_dinov3_encoding/encoder.py \
  --source outputs/crossing_exploration/rxr/run_20261130_05_xhigh \
  --output outputs/crossing_exploration/rxr/run_20261130_06_dinov3_encoding
```
