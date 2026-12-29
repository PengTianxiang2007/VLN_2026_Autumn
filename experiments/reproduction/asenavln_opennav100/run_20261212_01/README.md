# ASENA-VLN-4B 单卡 Open-Nav100

2026-12-12 UTC，GPU 6。目标为项目既有 Open-Nav100 的 100 条任务，10 个场景。
使用 [MIP 冻结清单](https://github.com/jianzhou0420/MIP/tree/52a3c1d66d83134e94bbf32e9faad1951a347f5a/splits) 中的标准 R2R 起点和朝向，Habitat seed 100。
[原版 StreamVLN](../../../deviation_progress/opennav100/run_20261211_online_01/README.md) 同任务、同 seed，按唯一 episode ID 配对。

本次仅用 ASENA，整模常驻单卡，按任务重置观测和动作。使用 NVIDIA 官方提示词、历史帧、控制器及停滞规则，按本项目 Open-Nav100 协议设置上限 500 步、成功半径 3 米。保留逐步 RGB、位姿、碰撞和最终评分。无监督、接管或轮间更新。
版本为工作区 Git `85b1f9e` 加本地 ASENA 改动，源码快照和数据哈希见输出的 `source/`。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-asenavln.sh
python3 scripts/evaluate.py --backbone asenavln --benchmark opennav100 --gpu 6 --episodes 100 \
  --output outputs/reproduction/asenavln_opennav100/run_20261212_01
```

[输出目录](../../../../outputs/reproduction/asenavln_opennav100/run_20261212_01/) 中的 `run.log` 记录当前推理，`result.json` 每完成一例追加一行。完成状态见 `launch.json`、`validation.json` 和 `summary.json`。

11:32:05 UTC 启动。物理 GPU 6 启动时空闲 30,562 MiB，启动进程 PID 3152054，模型进程 PID 3152060，使用独立目录和 GPU 锁。

## 最终结果

12:05:24 UTC 正常结束，耗时 33 分 19 秒。100 个唯一任务均已评分并通过[结果校验](../../../../outputs/reproduction/asenavln_opennav100/run_20261212_01/validation.json)，无技术跳过。两个进程均已退出，GPU 6 已释放。

ASENA 成功 76/100（76%），平均 SPL 0.7063。原版 StreamVLN 在相同任务和 seed 下成功 49/100（49%），平均 SPL 0.4385。平均 SPL 包含失败任务。两组 SR 相差 27 个百分点，平均 SPL 相差 0.2679。结果仅覆盖 Open-Nav100 冻结子集。
