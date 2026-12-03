# RxR 全程恢复 · Astra xhigh / low · Tool v2 重跑 02

[DeepSeek、Astra xhigh 与 low 的 30 例配对恢复回放](exports/deepseek_astra30_20261203_01/README.md)。

运行 01 的两个档位各有 126 次最终技术跳过，全部因 Codex 连续结束而未执行移动。Astra 工具路由日志报告 `code-mode host is disabled`。运行 02 使用历史 Astra 的原生 code-mode 调用接口，恢复对同一份 Tool v2 MCP 的访问。每个档位各自读取实时仿真工具产生的首例回执后，调度器才开放更多任务。

两档使用运行 01 的 126 个唯一 episode、同一份首次报警位姿、prompt、历史图、检查点与原版配对评分。每次从报警处独立执行全程恢复，Habitat seed 100，最多 300 个移动动作，Codex 走用户的 7892 代理。两档合计最多 15 个恢复 worker，保留原来的技术重试与原生评分规则。运行源码和 SHA256 记录在 manifest.json。

命令为 `python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_codex_astra_tool_v2_xhigh_low126_02/run.py submit`。[实时状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_astra_tool_v2_xhigh_low126_02/status.json)。

xhigh 技术跳过 0 例。Astra SR 114/126（90.48%），平均 SPL 0.5527。同批原版 SR 47/126（37.30%），平均 SPL 0.2809。

low 技术跳过 0 例。Astra SR 96/126（76.19%），平均 SPL 0.4798。同批原版 SR 47/126（37.30%），平均 SPL 0.2809。
