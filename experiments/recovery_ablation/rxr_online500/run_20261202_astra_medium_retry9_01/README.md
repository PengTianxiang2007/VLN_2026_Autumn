# RxR 在线报警恢复，9 条技术跳过并行重跑

从上轮最终技术跳过清单取全部 9 条，见[冻结任务](selection.json)。GPU 1 同时派发 9 个独立 Habitat worker。使用 GPT-6.2 Astra medium、Habitat seed 100，按首次报警返回帧接管，移动预算 300 步。复用上轮逐例计划、有效节点、提示词和冻结 worker，技术失败按原协议重试一次。首次派发前累计恢复版 SR 96/117（82.05%）、平均 SPL 0.528236，配对原版 SR 44/117（37.61%）、平均 SPL 0.285011。

实际调度命令为

```bash
/usr/bin/python3 -Bu /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining76_01/source/scripts/run_rxr_paired_checkpoint_recovery.py supervise /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_retry9_01
```

[状态与评分](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_retry9_01/status.json) · [参数与源码指纹](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_retry9_01/manifest.json)。

北京时间 18:36 确认调度 PID 1524960 与 9 个独立 worker，排队 0 条。

## 后台队列最终结果

- full：SR 9/9（100.00%），平均 SPL 0.594532。同 ID 和 seed 的原版：SR 3/9（33.33%），平均 SPL 0.227485。技术跳过 0 条。
