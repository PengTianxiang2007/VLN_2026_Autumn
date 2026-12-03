# Spotter 单窗口 Codex 判定计时

使用 Spotter 7870559354b77e845f7bb72f6f4ea7bddf5e195c 的 Codex 首轮调用分支、事件归并及 extract_json，处理 RoboCasa PnPCabToCounter（seed 195，episode 0）窗口 5。复用 run_20261128_03 首次运行的 p_w5.txt（53035 字节）与 wam_montage.png（1024×768）。快筛风险分 9。命令为 python3 experiments/reproduction/spotter/run_20261129_codex_window_01/run_once.py。使用用户指定的 codex-bin/codex 与 CODEX_HOME，经 127.0.0.1:7892。只读工作目录、新会话、单次 CLI 调用，未进入整集、重试或 API 回退循环。

单调时钟实测 69.557 秒，包含 CLI 启动、网络、服务端处理与退出。官方秒级时间戳差为 70000 ms。模型 gpt-6.1-sol，推理强度 xhigh。事件流记录一次 turn.completed，输入 35476 tokens（含缓存读取 12288），输出 928 tokens（含推理 812）。官方解析得到 intervene。干预计划仅作为模型输出保存。此次无首 token 或各阶段独立计时，样本量 1。

[计时摘要](../../../../outputs/spotter/run_20261129_codex_window_01/summary.json) · [官方解析结果](../../../../outputs/spotter/run_20261129_codex_window_01/verdict.json) · [CLI 事件](../../../../outputs/spotter/run_20261129_codex_window_01/judge.jsonl)
