# 自建 recovery harness · GPT-6.2 Sol xhigh · 15 例并行

换机重跑前，请先从[魔搭历史记录仓库](https://modelscope.cn/datasets/TianxiangPeng/VLN-2026-Autumn-Outputs)下载 `harness15-frozen-inputs.zip` 并解压到项目根目录。[下载与还原命令](../../../../docs/NEW_SERVER.md#从魔搭恢复历史-outputs)


复用 [Astra 15 例实验](../run_20261203_astra_paired_serial15_01/README.md) 的全部病例、首次报警位姿、prompt、历史观测、Tool v2 和自建 harness 源码快照。通过同一 Responses 端点请求 `gpt-6.2-sol`，思考档位为 `xhigh`。Habitat seed 100，300 步移动预算，使用原生 STOP 和评分。

GPU 1 上每例独立进程，首轮并发 15。技术中断可单独重试一次。记录接管至评分的墙钟时间、worker 总耗时、动作步数、SR、平均 SPL 和配对原版成绩。上一轮 Astra 的计时采用串行调度。

启动命令为 `python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_sol_xhigh_parallel15_01/run.py submit`。[冻结清单](selection.json) · [本地运行状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_sol_xhigh_parallel15_01/status.json) · [最终逐例成绩](summary.json)。

最终已评分 15/15，技术跳过 0 条。Sol SR 12/15（80.00%），平均 SPL 0.5132。同批原版 SR 6/15（40.00%），平均 SPL 0.3125。平均恢复时间 477.8 秒，平均步数 140.7。
