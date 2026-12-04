# RxR 500 条中的 126 个报警 episode · 自建 harness + Sol xhigh 完全接管

目标为旧机 500 条监督轨迹的 126 个唯一冻结报警 episode。复用 Sol 15 例的正式评分，仅运行其余 111 例。按 episode ID、seed、配对原版、报警边界和冻结输入哈希核对。采用 Sol 15 例保存的 harness 与 Responses transport 源码快照，gpt-6.2-sol xhigh，从实际首次报警帧接管，300 步移动预算，Habitat seed 100，原生 STOP 与评分。持续控制到终止，无交还。累计 SR 与平均 SPL 配对统计包含失败。

每例独立进程，限 30 路，按 GPU 1 的实际可用显存、在启动的上下文及主存补位。保留已登记的 R500 驻留权重。单例技术中断独立重试一次。核验版本和源码 SHA256 见 selection.json，存储实际输入和实现的快照在同名 outputs 目录。首次接管至评分计时写入每例 timing.json。

在仓库根目录运行 `python3 experiments/agent_recovery/rxr_harness_v001/run_20261203_sol_xhigh_full126_01/run.py submit`。需从中断继续时改为 `resume`。端点密钥交互输入。

[实时状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_sol_xhigh_full126_01/status.json) · [原 15 例](../run_20261203_sol_xhigh_parallel15_01/README.md) · [报警全集来源](../run_20261203_codex_astra_tool_v2_xhigh_low126_02/README.md)。

2026-12-03T20:31:41.066012+00:00 用户授权释放 GPU 0 的项目 Qwen 和 GPU 1 的驻留 StreamVLN。后续 worker 在物理 GPU 0、1 按负载分配，总并发上限沿用 30；已在途的 worker 继续原卡运行。每例 manifest 记录实际 GPU。本轮变更与快照见输出 dual_gpu.json 和 queue_dual_gpu.py.snapshot。

用户随后取消 30 路上限。通过同目录 parallel.py 启动所有尚未开始的首次尝试，与原调度共享逐 case、逐 attempt 锁、原始输入、评分及双卡资源分配。旧在途保留，旧调度继续负责重试和写出最终 summary.json。运行中请读[合并实时状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_sol_xhigh_full126_01/parallel_status.json)，区分已派发、已分配 GPU、已完成摆位和已评分。并发仅受当时可用显存和主存限制。

首轮存在向 Sol 上传请求体超时的技术中断。补充调度 parallel.py retries 立即派发首轮已退出、尚无评分的第二次尝试，也覆盖后续新发生的失败。第二次尝试保留同一动作与推理协议，仅将 requests 的连接/请求上传超时从 15 秒调整为 180 秒，读取超时仍为 600 秒。实际 transport 源码哈希保存在每例 manifest.json。

Sol 完全接管 SR 99/115（86.09%），平均 SPL 0.5273。

同 seed 原版 SR 44/115（38.26%），平均 SPL 0.2986。

技术跳过 11 条。[逐例摘要](summary.json)。

最终 115/126 条取得正式评分，11 条因端点并发限流（HTTP 429）技术跳过。Sol 完全接管 SR 99/115（86.09%）、平均 SPL 0.5273；配对原版 SR 44/115（38.26%）、平均 SPL 0.2986。
