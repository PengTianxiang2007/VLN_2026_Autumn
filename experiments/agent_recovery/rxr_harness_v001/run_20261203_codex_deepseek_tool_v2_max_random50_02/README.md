# DeepSeek Flash max · Tool v2 · 随机 50 例并行恢复

沿用[初次准备](../run_20261203_codex_deepseek_tool_v2_max_random50_01/README.md)的相同 50 个 episode。按数字 episode ID 排序，在排除已试六例的 120 个 RxR-CE 英语 Guide val_unseen 报警案例中按 seed 20261202 无放回抽样，不按历史结果筛选。[冻结清单](selection.json)。

Codex + DeepSeek Flash max，Tool v2，GPU 1 同时 50 个独立 Habitat worker，各自维护上下文。保留 Qwen 首次报警实际帧的 RGB、位姿、有效节点和原始导航指令，原生 Habitat seed 100、每例 300 个移动动作。技术中断独立重试一次，以唯一 episode 的正式评分和相同 seed 原版计算 SR 与平均 SPL。

本次采用支持指定 worker 入口的历史调度器以记录各次耗时。逐 attempt 的 timing.json 保存 worker 墙钟及接管到评分时间，整批结束写入 summary.json。源码、实际 Git 版本、哈希与配置保存于输出 manifest.json。[实时状态和配对评分](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_random50_02/status.json)。

```bash
python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_random50_02/run.py launch /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn
```

GPU 1 后台主管 PID 2359948 已派发全部 50 个独立 worker。已核对两轮启动使用完全相同的 50 个唯一 episode，50 个实际 worker 均存活，报警位姿核验与 Codex 新会话均为 50/50。启动确认时当前版和配对原版 SR、平均 SPL 均暂无，已评分 0 条，排队 0，技术跳过 0。后续以实时状态文件为准。

## 后台队列最终结果

- full：SR 12/42（28.57%），平均 SPL 0.178930。同 ID 和 seed 的原版：SR 14/42（33.33%），平均 SPL 0.231616。技术跳过 8 条。
