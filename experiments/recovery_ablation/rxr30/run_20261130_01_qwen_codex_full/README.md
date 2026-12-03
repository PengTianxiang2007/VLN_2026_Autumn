# RxR 30 条本地 Qwen27B 完整 Codex 评审与恢复

复用 2026-11-27 Astra medium 完整方法的同 30 个原版失败 episode、原始观测、v002 active 候选与原生配对分数。每个 episode 从头通过本地 Qwen3.8-27B-FP8 的 Codex CLI 会话执行 v006.1 资格与去重、codex_memory_v002 偏航识别、末段评审和首次报警后的原会话 fork。保留 5 帧可用延迟、6 帧补图、显式回退点提示和 240 个移动动作。Habitat seed 100，原轨迹前缀计入 SPL，未报警沿用原分，技术中断单列。

GPU0（41993）和 GPU1（49049）各一条工作队列、各一项本地模型服务。两路的个人 CODEX_HOME 分别为 /mnt/nas/gezuhao/PengTianxiang/codex-qwen27b/gpu0/home 和 gpu1/home（同父目录）。模型别名 route53-qwen27b，medium。保留原端口并启用开发者消息和原生工具调用，服务入口及模板快照见[模型服务目录](../../../../outputs/model_services/rxr30_qwen_full_20261130T032224Z/)。

启动命令为 `RXR30_QWEN_FULL=1 python3 -Bu scripts/run_rxr30_ablation.py launch`。运行清单、实际源码快照、会话与动作回执以及[配对评分汇总](../../../../outputs/recovery_ablation/rxr30/run_20261130_01_qwen_codex_full/summary.json)按例保存。历史对照见[原版 full 组](../run_20261127_01/README.md)。

本机 Responses 适配器将 Codex 的 JSON Schema 原样交给 vLLM 约束解码，把完整模型输出编码为 Codex 可读取的事件。两路实际端点保存在本次源码快照的 qwen_gpu0.toml、qwen_gpu1.toml。

2026-11-30 03:36 UTC 已正式启动。调度器 PID 1687463，按场景分配 15+15。GPU0 worker 1687474 在 episode 311，GPU1 worker 1687483 在 episode 99，两路均取得通过应用层校验的正式 Codex 评审回执。启动前的独立检验确认恢复 fork 能调用 observe，读取图像并完成该轮。确认时两条在评审、28 条待处理、技术跳过 0；当前与同批配对原版的 SR、平均 SPL 均暂无，已评分 0 条。按要求交后台。

2026-11-30 已按要求停止旧队列并保留全部记录。停止前已评分 1（当前与同 seed 原版均为 SR 0/1、平均 SPL 0），技术中断 4，另两例在评审中取消。修复后从头运行[新批次](../run_20261130_02_qwen_codex_full/README.md)。
