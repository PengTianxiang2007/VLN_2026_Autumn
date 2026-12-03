# 自建 harness + Astra xhigh、low 串行计时

直接复用 [Codex 串行两例](../run_20261203_codex_astra_xhigh_low_serial2_01/README.md) 的冻结输入和顺序，依次运行 xhigh R498、xhigh R088、low R498、low R088。自建 harness 最多同时运行一例。

用户要求两条队列同时推进。自建队列通过 `run.py start-now` 解除等待，GPU 1 与本次 Codex 队列共享，两条队列使用独立的 CPU 核。原先等待的自建调度器没有启动导航任务。[调度变更记录](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_direct_astra_xhigh_low_serial2_01/schedule_update.json)。

复用 [自建 Astra xhigh 20 例](../run_20261203_direct_astra_xhigh20_01/README.md) 的 runner、Tool v2 和 Responses 请求代码，通过同一端点调用 GPT-6.2 Astra。两档使用同一报警帧、prompt、观测历史、seed 100、300 步预算和原生评分。每例记录从报警接管到评分的恢复耗时及 worker 总耗时。技术中断最多重试一次。

启动命令为 `python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_direct_astra_xhigh_low_serial2_01/run.py submit`。[运行清单](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_direct_astra_xhigh_low_serial2_01/manifest.json) · [状态与逐例成绩](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_direct_astra_xhigh_low_serial2_01/status.json)。

xhigh 技术跳过 0 条。自建 harness SR 2/2（100.00%），平均 SPL 0.8667。同批原版 SR 2/2（100.00%），平均 SPL 0.9660。平均恢复耗时 298.9 秒。

low 技术跳过 0 条。自建 harness SR 2/2（100.00%），平均 SPL 0.8612。同批原版 SR 2/2（100.00%），平均 SPL 0.9660。平均恢复耗时 296.0 秒。
