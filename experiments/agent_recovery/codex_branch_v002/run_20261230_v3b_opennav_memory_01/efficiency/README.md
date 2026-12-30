# OpenNav-100 三组消融的效率记录

2026-12-30 UTC。按用户要求，回补并持续整理[消融实验](../README.md)的模型用量、工具调用、图像和耗时，供后续分析使用。读取三组各 100 条任务的原始日志，额外读取同任务、同 seed 的[历史完整 V3-B](../../run_20261229_v3_prompt_01/b_full/README.md)。只读导出，不参与在线推理。输出在对应的 outputs 目录下，入口为 collect.py，传入 --watch 后持续更新。

## 数据文件

完整快照为 efficiency.zip。CSV 均使用带 BOM 的 UTF-8，可用表格软件直接打开。snapshot.json 给出 UTC 截止时间、在途和已评分数量、并行度、限流信号和审计警告。

| 表 | 每行及用途 |
|---|---|
| summary.csv | 各组总量和每任务均值。observed 是本组已评分样本，full_b_matched 是这些样本逐条匹配的历史完整版。未触发报警的任务计入分母。 |
| stage_summary.csv | 每组按 review 复核、select 选路、execute 执行汇总，均值、中位数和 P90 的分母为实际进入该阶段的次数。 |
| paired.csv | 同一任务和种子的消融版、历史完整版和两者差值。delta 为消融减完整版。 |
| episodes.csv | 每次任务尝试，含成功、SPL、步数、接管频次、总耗时、原生专家调用和交还等待。 |
| alarms.csv | 每次报警的复核结论、策略、报警和暂停帧、监督延迟、交还帧、工具与 Token。误报放行也保留。 |
| stages.csv | 每个会话阶段的开始和结束、模型、推理强度、并发、耗时、工具分类与 Token。 |
| model_usage.csv | 每次具有新增用量的 Codex 回报，含当次用量和当前会话累计值。 |
| tools.csv | 每次导航工具调用，含调用 ID、时间、工具、报错标记、请求和返回帧号、转向、实际动作步数。 |
| qwen.csv | 独立的 Qwen4 监督调用，记录任务类型、帧号、图片数、输入和输出 Token、耗时。 |

## 统计口径

- group 为 full_b（历史完整版）、no_spatiotemporal（禁读时空）、no_progress（禁读进度）或 neither（均禁读）。主键为 group、episode、seed、attempt，逐层增加 alarm、stage 和序号。导航 seed 100，Qwen4 seed 2。历史完整版为独占专家调度，本轮使用共享专家，墙钟时间差还受并发、排队和异步监督时机影响。
- 只有 status 为 scored 且 checks 为 ok 的正式尝试进入汇总。running、unfinished、interrupted 在明细另列，发生重试时保留旧尝试的用量。final score 所在的 attempt 由 scored.json 确定。阶段仍在进行时，stage_seconds 先记 0，已发生的模型用量与工具调用按已写入日志记账。
- Codex 的 usage.total 跨阶段累计，每次报警从零开始求差，并与 usage.last 交叉检查。累计列 cumulative_* 仅用于核对，请勿相加。input_tokens 已含 cached_input_tokens。uncached_input_tokens 为输入减缓存命中。cache_write_input_tokens 单列。output_tokens 已含 reasoning_output_tokens。total_tokens 已含输入和输出。Qwen 用量单列。
- model_usage_events 按有新增用量的记录计数，不能据此还原底层 HTTP 重试次数。tool_calls 按各阶段 call_id 去重，含 tool_errors 和返回空结果的调用。observe 为显式取图，turn 为转向，forward 为前进，choose_recovery 为方案选择，handoff 为交还。一次工具可产生多步动作，movement_steps 按实际执行计数。
- images 统计工具实际返回的图片次数，分为 observe_images 和 motion_images。unique_frames 在本行统计范围内按帧号去重，repeated_images 为重复返回次数。图像随上下文被模型再次读取的次数不在此列。工具和模型用量按会话阶段独立记录，序号不要求一一对应。
- stage_seconds 为已结束阶段墙钟耗时，聚合时相加，含模型和工具交互。broker_seconds 是外层调度器量得的阶段时间。start_concurrency 为该阶段开始时的并发会话数。elapsed_seconds 是本次导航实际耗时。resume_queued_s 为交还后等待专家的累计秒数，包含在 expert_open_after_handoff_s 内。并行监督与导航会重叠，各项耗时不能直接相加计算整批时间。
- 取原始日志回补，约每分钟刷新一次，调度结束后再生成最终快照。离线重建从仓库根目录执行 `python3 -B experiments/agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01/efficiency/collect.py`。已有写入进程时可直接复制 outputs 同路径下的 efficiency.zip。
