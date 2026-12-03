# RxR 126 例全程恢复 · Codex + GPT-6.2 Astra · Tool v2

在同一批 126 个有配对原版成绩的 RxR-CE English Guide val_unseen 首次报警 episode 上，分别重跑 `gpt-6.2-astra` 的 `xhigh` 和 `low`，共 252 次。首次接管位姿、原始导航指令、有效节点 JSON、历史 RGB 与同批 DeepSeek 全程恢复一致。Habitat seed 100，每例恢复预算 300 个移动动作，`finish_return` 执行原生 STOP，按整条轨迹评分。每个 case、每个档位新开 Codex 会话。

两组使用 DeepSeek 批次冻结的 Tool v2 和同一套上下文管理方式。两组均直接调用 MCP 的 `observe`、`step`、`read_checkpoints`、`get_past_frame`，`step` 的 `count` 和 `show` 控制动作数和回传观测。固定 Codex CLI 为 `/mnt/nas/gezuhao/PengTianxiang/codex-bin/codex`，登录目录为 `/mnt/nas/gezuhao/PengTianxiang/.codex`，远端模型请求走 `http://127.0.0.1:7892`。两个档位使用同一 CLI 原生登录、同一份工具源码及 prompt。

按 [case 和唯一 episode ID](selection.json) 排序，对每例交替派发两个档位；**两个档位合计最多 15 个在途恢复 worker**。当前 DeepSeek 126 例队列结束并退出所有恢复 worker 后，主管自动等候 GPU 1 有可用显存再启动；技术失败按原协议独立重试一次。每个档位用自己已取得正式评分的唯一 episode 对照同 seed 原版，平均 SPL 包含失败。两档直接比较另统计两档均已评分的 episode 交集。

提交命令为 `python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_codex_astra_tool_v2_xhigh_low126_01/run.py submit`。冻结输入、启动器、源码 SHA256、实际 Git 提交与完整配置保存在输出目录的 manifest.json 和 source 目录。各次尝试保存工具回执、逐步观测、会话记录、计时和正式或技术结果。[队列状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_astra_tool_v2_xhigh_low126_01/status.json)

xhigh 技术跳过 126 例。Astra 暂无，已评分 0 条。同批原版 暂无，已评分 0 条。

low 技术跳过 126 例。Astra 暂无，已评分 0 条。同批原版 暂无，已评分 0 条。

两档所有最终技术异常均为连续结束而没有执行移动。Codex 工具路由报告 `code-mode host is disabled`。使用 Astra 原生工具路由的后续试验见[运行 02](../run_20261203_codex_astra_tool_v2_xhigh_low126_02/README.md)。
