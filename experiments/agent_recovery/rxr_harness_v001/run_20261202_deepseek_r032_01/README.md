# DeepSeek 单例恢复 · R032

验证独立 harness 的工具调用、图像上下文及 Habitat 原生评分。选择曾分析过的 R032（episode 3395），使用 Qwen 首次报警时已经返回的有效节点与该次原始 prompt，接管 F143，Habitat seed 100，移动预算 300。图像与动作以本次 Habitat 实际执行为准。历史 Astra medium 的 223 步及评分只用于事后比较。

源 case 为工作树 3112 的 RxR online500 Astra medium50 第一批。原始输入、代码快照、Git 提交、哈希与执行日志保存到本次独立 outputs 目录。基础提交 048c74a，改动包括独立循环和 RxR 接管入口。使用已有 StreamVLN 环境，密钥通过不回显的终端输入或环境变量 DEEPSEEK_API_KEY 读取。

```bash
python3 scripts/run_rxr_recovery_harness.py \
  --case /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium50_01/full/R032/attempt_01 \
  --output outputs/agent_recovery/rxr_harness_v001/run_20261202_deepseek_r032_01 \
  --gpu 1 --model deepseek-flash
```

## 结果

已完成 1 条，技术跳过 0 条。F143 重放的前视 RGB 与原始观测平均绝对像素差为 0。DeepSeek 在 138 轮请求中调用 observe 2 次、read_checkpoints 1 次、get_past_frame 19 次、step 126 次。所有工具调用均正常返回。Habitat 执行 176 次前进、45 次左转、42 次右转，共 263 个移动动作。模型在 F406 主动执行 STOP，剩余 37 步，离目标 27.1401 米。

| 同 episode 3395、seed 100 | SR | 平均 SPL |
|---|---:|---:|
| 独立 harness + DeepSeek Flash | 0/1（0%） | 0.0000 |
| 原版 StreamVLN | 0/1（0%） | 0.0000 |
| 历史 Codex + Astra medium | 1/1（100%） | 0.2570 |

第 24 轮要求连续前进 5 步，参数为 `show: [5]`。F179 至 F183 的原始图像全部保存在 frames/，下一轮仅新增 F183 图像。最后一次请求的输入为 46,770 tokens。该例验证了独立模型调用、历史帧查询、动作执行、上下文选帧及原生 STOP 评分。R032 恢复失败，单例不足以估计总体成功率。

[原生评分](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_deepseek_r032_01/result.json) · [上下文与工具记录](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_deepseek_r032_01/context.jsonl) · [输入与版本](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_deepseek_r032_01/manifest.json)。仿真进程正常退出，结束后 GPU 1 显存占用为 0 MiB。
