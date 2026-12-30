# 自建 Harness 与 Codex V3-B 的效率记录

沿用[消融统计口径](../../../codex_branch_v002/run_20261230_v3b_opennav_memory_01/efficiency/README.md)。每分钟刷新一次，结束后再导出。按组别、任务、seed 100 区分同号任务。记录在本实验 outputs 的 efficiency 目录中，完整包为 efficiency.zip。

- summary.csv 按组展示正式评分数、原版和两种 Recovery 的成功数、SR 与含失败的平均 SPL。paired.csv 逐条配对正式结果和接管详情，包含原版与完整 Codex 对照。只有本轮已评分的任务进入效果统计。
- episodes.csv、alarms.csv、stages.csv、tools.csv、model_usage.csv、qwen.csv 为逐项效率明细。source 区分 api 和 codex。包含历史库全部样本，尝试按 scored、running、unfinished、interrupted 分列。efficiency.csv 仅比较同任务、同 seed、两侧日志校验正常的正式结果，stage_summary.csv 只统计这些样本实际进入过的阶段。
- http.csv 逐个记录 API HTTP 请求，包含阶段、请求序号、尝试次数、请求大小、耗时、状态码或异常。重试按相同 exchange 关联。Codex 历史日志只提供模型用量事件，不能还原底层 HTTP 重试次数。
- input_tokens 已含 cached_input_tokens，output_tokens 已含 reasoning_output_tokens。累计列 cumulative_* 不可相加。图片数为工具实际返回数，非历史重发次数。elapsed_seconds 是一次导航墙钟时间，stage_seconds 为阶段内模型与工具用时。Qwen 单独统计，并行部分与导航重叠。历史 Codex 的调度和缓存不同，耗时差异无法完全归因到模型。
