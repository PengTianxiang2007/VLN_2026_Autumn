# Sol xhigh 移交控制权 · 冻结 15 例续跑

复用 R500 正式评分，按同一份冻结清单依次跑其余 14 个不同 episode。首次报警位姿、GPT-6.2 Sol xhigh、Qwen 监督、Habitat seed 100、共享 300 步移动预算、每例最多三次干预和原生评分与 R500 一致。只对技术中断另建 attempt 重试一次。累计 SR 与平均 SPL 按同 seed 唯一 episode 配对，含失败。每例恢复墙钟由 placement.json 至 result.json 计；队列预加载 StreamVLN，R500 的中断与加载计时单列。

保留 R500 已驻留的权重和进程。新队列在 GPU 1 的空余显存内串行，整批共用一个策略实例；每次移交清空缓存、动作队列与监督历史。队列完成释放额外副本。监督沿用旧机项目原有 Qwen 服务。命令在仓库根目录运行，交互输入端点密钥。

```bash
python3 experiments/agent_recovery/rxr_harness_v001/run_20261203_sol_handoff_remaining14_01/run.py
```

[动态进度](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_sol_handoff_remaining14_01/status.json) · [R500 复用记录](../run_20261203_sol_handoff_r500_02/README.md)。每例运行目录保存实际源码、动作、上下文和评分。

移交版 SR 9/15（60.00%），平均 SPL 0.4545。

配对原版 SR 6/15（40.00%），平均 SPL 0.3125。

技术跳过 0 条。[最终汇总](summary.json)。
