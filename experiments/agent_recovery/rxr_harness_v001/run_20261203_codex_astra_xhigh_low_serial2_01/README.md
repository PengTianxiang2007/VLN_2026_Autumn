# Codex + Astra xhigh、low 串行计时

从同批 20 例的冻结清单顺序取前两例，R498（episode 10485）和 R088（episode 3361）。按 xhigh R498、xhigh R088、low R498、low R088 的顺序跑，整轮最多一个恢复 worker。

复用 [Codex Astra 126 例运行 02](../run_20261203_codex_astra_tool_v2_xhigh_low126_02/README.md) 冻结的工作代码和输入，使用 GPT-6.2 Astra、原生 code-mode Tool v2、7892 代理、seed 100 和 300 步移动预算。两档均从同一首次报警帧接管，使用原生评分。技术中断最多重试一次，导航失败正常计分。每例保存报警接管到正式评分的耗时和 worker 总耗时。

启动命令为 `python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_codex_astra_xhigh_low_serial2_01/run.py submit`。使用空闲 GPU 1。[实时状态和逐例成绩](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_astra_xhigh_low_serial2_01/status.json) · [运行清单](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_astra_xhigh_low_serial2_01/manifest.json)。

xhigh 技术跳过 0 条。Codex SR 2/2（100.00%），平均 SPL 0.8014。同批原版 SR 2/2（100.00%），平均 SPL 0.9660。平均恢复耗时 419.5 秒。

low 技术跳过 0 条。Codex SR 2/2（100.00%），平均 SPL 0.6887。同批原版 SR 2/2（100.00%），平均 SPL 0.9660。平均恢复耗时 743.7 秒。
