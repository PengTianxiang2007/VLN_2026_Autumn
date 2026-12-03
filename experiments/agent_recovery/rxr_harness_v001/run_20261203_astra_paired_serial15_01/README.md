# GPT-6.2 Astra 两档配对串行计时 · 15 例

用同一批 15 个 RxR recovery case 测量两种耗时差异。每套实现内比较 low 和 xhigh，每个档位内比较自建 harness 和 Codex。

从上一批 20 例的冻结清单按 case ID 排序，以采样种子 20261203 无放回抽取 15 例。Codex 和自建 harness 各有一条串行队列，各跑两档合计 30 项。两条队列共享 GPU 1，各使用独立 CPU 核。同一例的两档在各队列中相邻执行，奇数例先 xhigh，偶数例先 low。

复用两例验证时的 [Codex worker](../run_20261203_codex_astra_xhigh_low_serial2_01/README.md) 和 [自建 harness worker](../run_20261203_direct_astra_xhigh_low_serial2_01/README.md) 的冻结源码。沿用各自已验证的 Astra 接入方式、Tool v2、冻结首次报警位姿、prompt、历史图像、seed 100、300 步预算和原生评分。技术中断最多重试一次。

主指标为接管到评分的墙钟时间。每例同时保存 worker 总耗时、前进和转向步数、正式评分及原版成绩。每项耗时比较使用两边都有评分的同一批 episode，省时比例为平均耗时差除以参考组平均耗时。

启动命令为 `python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_astra_paired_serial15_01/run.py submit`。[冻结清单](selection.json) · [本地运行状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_astra_paired_serial15_01/status.json) · [最终配对统计](summary.json)。

状态为 completed。

codex xhigh 技术跳过 0 条。当前 SR 12/15（80.00%），平均 SPL 0.5626。同批原版 SR 6/15（40.00%），平均 SPL 0.3125。平均恢复耗时 369.8 秒，平均步数 111.3。

codex low 技术跳过 0 条。当前 SR 10/15（66.67%），平均 SPL 0.4919。同批原版 SR 6/15（40.00%），平均 SPL 0.3125。平均恢复耗时 264.2 秒，平均步数 113.0。

harness xhigh 技术跳过 0 条。当前 SR 12/15（80.00%），平均 SPL 0.5753。同批原版 SR 6/15（40.00%），平均 SPL 0.3125。平均恢复耗时 363.3 秒，平均步数 106.9。

harness low 技术跳过 0 条。当前 SR 10/15（66.67%），平均 SPL 0.4967。同批原版 SR 6/15（40.00%），平均 SPL 0.3125。平均恢复耗时 213.9 秒，平均步数 104.8。

codex_low_vs_xhigh 配对 15 条，平均省时 105.6 秒，省时比例 28.56%。

harness_low_vs_xhigh 配对 15 条，平均省时 149.5 秒，省时比例 41.14%。

xhigh_harness_vs_codex 配对 15 条，平均省时 6.5 秒，省时比例 1.74%。

low_harness_vs_codex 配对 15 条，平均省时 50.3 秒，省时比例 19.05%。
