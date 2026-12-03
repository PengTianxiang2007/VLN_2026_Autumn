# RxR · Qwen 在线并行监督两例

GPU 1 原生 StreamVLN 实际导航，GPU 0 为常驻 Qwen3.8-27B-FP8，六帧选点、same 保留较早帧。三个有序工作线程分别做选择、去重和无规则偏航评审，每段最多取八帧。原生每个动作之前检查未确认帧数，最多十二帧。首次报警后保存当时实际位置，语义前缀停在最后确认的节点；选点、去重和原生导航继续至终止帧。

固定同场景的 N007（episode 1063）和 N013（episode 8494），用于覆盖此前离线评审中途报警和全程未报警两种情况。两条都从 Habitat 原生起点重跑。[样本及同 seed 原版成绩](episodes.json)。Habitat seed 100，Qwen seed 2，提示词与 152 条无规则实验逐字节一致。版本和源码快照见同名 outputs 目录的 plan.json、source/。逐帧 RGB、位姿、窗口、等待、语义进度和报警见每例 capture/ 子目录。

本次实际启动命令如下，新试跑使用独立输出目录。

```bash
cd /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/backbone/streamvln
CUDA_VISIBLE_DEVICES=1 PYTHONPATH=/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/backbone/streamvln/streamvln:/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/backbone/streamvln:/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/benchmarks/habitat_ce/habitat-lab-v0.2.4/habitat-lab:/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/benchmarks/habitat_ce/habitat-lab-v0.2.4/habitat-baselines:/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 NUMBA_CACHE_DIR=/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/.runtime/numba/streamvln HABITAT_SIM_LOG=quiet MAGNUM_LOG=quiet OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STREAMVLN_VENV=/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/backbone/streamvln/.venv /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/backbone/streamvln/.venv/bin/python -m torch.distributed.run --standalone --nproc_per_node=1 streamvln/streamvln_eval_rxr.py --model_path /mnt/nas/gezuhao/shared_dataset/Resource_Peng/models/StreamVLN_R2R_v1_3 --habitat_config_path config/vln_rxr.yaml --eval_split val_unseen --output_path /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/outputs/deviation_progress/rxr30_v006/run_20261201_online_qwen2_01 --capture_manifest /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/experiments/deviation_progress/rxr30_v006/run_20261201_online_qwen2_01/episodes.json --qwen_supervision /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/experiments/deviation_progress/rxr30_v006/run_20261201_online_qwen2_01/config.json
```

## 两例实跑结果

两条均取得原生正式评分，技术跳过 0。在线版 SR 1/2（50.0%）、平均 SPL 0.5000；同 ID、Habitat seed 100 的原版 SR 1/2（50.0%）、平均 SPL 0.5000。本轮为固定功能样例。

| case | 动作数 | 有效节点含终点 | 偏航判定次数 | 首次报警 | 最大未确认帧数 | 行进等待 | 终点等待 | 从初始观测到监督完成 |
|---|---:|---:|---:|---|---:|---|---:|---:|
| N007 | 136 | 11 | 7 | F48→F58，返回时 F64 | 12 | 5 次，共 10.90 秒 | 0.86 秒 | 61.46 秒 |
| N013 | 22 | 2 | 2 | 全程未报警 | 12 | 1 次，共 2.34 秒 | 3.90 秒 | 12.62 秒 |

N007 在 F11、F17、F29、F41、F59 等待；F48 是报警前最后确认的语义进度。N013 在 F11 等待，到 F22 确认完整任务指令。每个动作边界检查得到两例均最多 12 个未确认观测。时间从 F0 开始，包括导航推理、动作、录制与监督，单列行进阻塞及终止段排空，不含模型启动。逐段输入帧、模型原答、语义前缀和报警实际帧见[两例汇总](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_online_qwen2_01/supervision_summary.json)列出的采集目录下的 qwen_supervision/events.jsonl。
