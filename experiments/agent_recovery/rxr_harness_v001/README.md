# RxR 导航 recovery harness v001

后续 RSI 新跑和续跑均须使用整套 StreamVLN 常驻 GPU 的 worker，跨案例和轮次复用。历史实验中的逐层 CPU 卸载、逐例加载配置严禁沿用。见[仓库运行规范](../../../AGENTS.md)。

[Codex Sol low 局部接管与轮间经验更新，固定 20 例 × 4 轮](run_20261210_codex_sol_low_handoff_rsi20_01/README.md)。

[Sol xhigh 完全接管 · 126 个报警 case，复用 15、补跑 111](run_20261203_sol_xhigh_full126_01/README.md)。最终 115/126 条取得正式评分，11 条因端点并发限流（HTTP 429）技术跳过。Sol 完全接管 SR 99/115（86.09%）、平均 SPL 0.5273；配对原版 SR 44/115（38.26%）、平均 SPL 0.2986。

[Sol xhigh 移交版 · 冻结 15 例续跑](run_20261203_sol_handoff_remaining14_01/README.md)。

[Sol xhigh 移交控制权 · R500 单例验证](run_20261203_sol_handoff_r500_02/README.md)。移交版 SR 1/1（100%）、平均 SPL 0.4562；配对原版 0/1（0%）、平均 SPL 0.0000。

## 同一批 15 例的恢复结果

五个恢复版本使用相同的 15 个 RxR episode、首次报警帧、seed 100 和 300 步动作预算，各完成 15/15 例。平均 SPL、恢复耗时和步数均含失败案例。恢复耗时从接管计至写出评分，原版耗时由报警帧与终止帧的观测时间戳估算。

| 版本 | SR | 平均 SPL | 平均恢复耗时 | 接管后平均步数 |
|---|---:|---:|---:|---:|
| 自建 harness + Sol xhigh | 12/15（80.0%） | 0.5132 | 7 分 58 秒 | 140.7 |
| 自建 harness + Astra xhigh | 12/15（80.0%） | 0.5753 | 6 分 03 秒 | 106.9 |
| Codex + Astra xhigh | 12/15（80.0%） | 0.5626 | 6 分 10 秒 | 111.3 |
| 自建 harness + Astra low | 10/15（66.7%） | 0.4967 | 3 分 34 秒 | 104.8 |
| Codex + Astra low | 10/15（66.7%） | 0.4919 | 4 分 24 秒 | 113.0 |
| 原版 StreamVLN | 6/15（40.0%） | 0.3125 | 约 23 秒 | 76.3 |

Astra 的 Codex 与自建队列各自串行，Sol 使用 15 个并行进程。Sol 与 Astra 的耗时比较包含并发条件的影响。[Sol 逐例成绩](run_20261203_sol_xhigh_parallel15_01/summary.json) · [Astra 四组逐例成绩与配对耗时](run_20261203_astra_paired_serial15_01/summary.json)

## 实验记录

[自建 harness · GPT-6.2 Sol xhigh · 同批 15 例并行](./run_20261203_sol_xhigh_parallel15_01/README.md)。

[Codex 与自建 harness · Astra 两档 15 例配对串行计时](./run_20261203_astra_paired_serial15_01/README.md)。

[自建 harness + Astra xhigh、low 同两例串行计时](./run_20261203_direct_astra_xhigh_low_serial2_01/README.md)。

[Codex + Astra xhigh、low 同两例串行计时](./run_20261203_codex_astra_xhigh_low_serial2_01/README.md)。

[自建 harness + GPT-6.2 Astra xhigh · 同一份 20 例清单](./run_20261203_direct_astra_xhigh20_01/README.md)。

[自建 harness 直连 DeepSeek，max 档，20 例 10 路](./run_20261203_direct_deepseek_max20_01/README.md)。

[Astra xhigh / low · Tool v2 重跑 02](./run_20261203_codex_astra_tool_v2_xhigh_low126_02/README.md)

[Astra xhigh / low · 126 例全程恢复配对队列 · Tool v2](./run_20261203_codex_astra_tool_v2_xhigh_low126_01/README.md)

[RxR 报警全集 126 例 · DeepSeek max 补跑](run_20261203_codex_deepseek_tool_v2_max_complete126_01/README.md)

[Codex + DeepSeek max · Tool v2 随机 50 例](run_20261203_codex_deepseek_tool_v2_max_random50_02/README.md)

[Tool v2 · DeepSeek max 五例并行计时](run_20261203_codex_deepseek_tool_v2_max5_01/README.md)

[Tool v2 · Codex + DeepSeek 五例恢复](run_20261202_codex_deepseek_tool_v2_highspl5_01/README.md)

本版本直接调用多模态模型。每个 episode 新开一段上下文，模型可以按顺序调用 observe、read_checkpoints、get_past_frame 和 step。在一次 step 中，count 指定同一动作的执行次数，show 列出要回传图像的步序号（从 1 起）。省略 show 时回传最后一张，空列表仅回传状态。原始观测全部保存，模型可按帧号补看。接口发送原尺寸 JPEG，磁盘保存 PNG。context.jsonl 逐轮记录工具参数、实际回传的文字与图像帧号。

[DeepSeek 首次单例验证 R032](run_20261202_deepseek_r032_01/README.md)

[DeepSeek Flash 并行五例历史高 SPL 任务](run_20261202_deepseek_highspl5_01/README.md)

[Codex + DeepSeek Flash 同五例并行接管](run_20261202_codex_deepseek_highspl5_01/README.md)

[仅替换 Astra 底层模型的五例重跑前检查](run_20261202_codex_deepseek_astra_parity_01/README.md)
