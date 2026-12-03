# DeepSeek Flash 并行恢复 · 五个历史高 SPL case

从 126 个有 Codex Astra medium 正式成绩的 RxR 报警 episode 中，排除已测 R032。七例的历史 recovery SPL 达到 1.0。选取其中两例原版失败、Codex 成功的任务，以及原版成功且历史接管实际移动步数最少的三例。五例均有接管后的真实移动。筛选用于验证在历史较易样本上的表现。

| Case | Episode | 历史 Codex 移动步数 | 历史 Codex SPL |
|---|---:|---:|---:|
| R383 | 5246 | 4 | 1.0 |
| R393 | 10342 | 8 | 1.0 |
| R109 | 1635 | 51 | 1.0 |
| R311 | 526 | 76 | 1.0 |
| R165 | 1467 | 78 | 1.0 |

沿用上一轮独立 harness、DeepSeek Flash、原 case 的 prompt、Qwen 报警位姿和节点记录、同 seed 100 对照与 300 移动预算。GPU 1 上并行 5 个独立 Habitat 进程，每例单独维护上下文。仓库基础版本 048c74a；每例保存源码快照与 SHA256，整批选择保存至 selection.json。

```bash
python3 experiments/agent_recovery/rxr_harness_v001/run_20261202_deepseek_highspl5_01/run.py \
  --reference /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/outputs/recovery_ablation/rxr_online500 \
  --output outputs/agent_recovery/rxr_harness_v001/run_20261202_deepseek_highspl5_01 --gpu 1
```

## 正式评分

五个进程均正常完成，技术跳过 0 条。各例均由模型执行原生 STOP；R311 在用完 300 个移动动作后执行免费 STOP。

| Case | DeepSeek 结果 | 接管移动步数 | 停止时距目标（米） | 同 seed 原版 |
|---|---|---:|---:|---|
| R383 | 失败 | 156 | 22.10 | 成功 |
| R393 | 失败 | 40 | 3.96 | 成功 |
| R109 | 成功，SPL 1.0000 | 38 | 1.51 | 成功 |
| R311 | 失败 | 300 | 8.13 | 失败 |
| R165 | 失败 | 244 | 10.08 | 失败 |

| 版本 | SR | 平均 SPL |
|---|---:|---:|
| 独立 harness + DeepSeek Flash | 1/5（20%） | 0.2000 |
| 原版 StreamVLN | 3/5（60%） | 0.5942 |
| 历史 Codex + Astra medium | 5/5（100%） | 1.0000 |

五例按历史 Codex 高 SPL 选择。DeepSeek 在两例原版失败的任务上均未恢复成功。GPU 1 已释放，结束时显存占用 0 MiB。[配对评分与逐例原始数值](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_deepseek_highspl5_01/summary.json) · [冻结样本和历史评分来源](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_deepseek_highspl5_01/selection.json)。
