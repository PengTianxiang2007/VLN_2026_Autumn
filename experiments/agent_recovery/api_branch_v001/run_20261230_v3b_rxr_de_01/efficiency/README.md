# RxR D、E 效率记录

2026-12-30 21:55 UTC 已完成 600 条正式配对，审计未报异常。API 并发峰值 9，未记录到限流。5,502 次 HTTP 200，6 次 502。按正式评分尝试统计，StreamVLN 工具调用 3,015 次，输入 99,020,406 token，输出 614,915 token。ASENA 工具调用 1,142 次，输入 50,139,164 token，输出 244,370 token。两次技术中断单独记录，两条均已补评。原始输入统计含缓存命中。

同名 outputs 下的 efficiency 目录每分钟更新，调度结束再汇总一次。沿用前批的模型、工具、监督、图像及计时统计。summary.csv 按专家汇总已正式评分的原版与 API 版成功率和平均 SPL，paired.csv 有逐条结果、子集、报警、移动和接管时长。此前没有运行过这 600 条的 Codex 对照。

episodes、alarms、stages、model_usage、tools、qwen 分别记录导航、报警、三阶段、模型用量、工具和异步监督。http.csv 记录每次请求耗时、状态、路由名与重试，不保存凭据。input_tokens 已含缓存命中，output_tokens 已含推理用量。汇总按通过日志校验的已评分样本计算，snapshot.json 单列异常、状态、并发与限流。完整导出见 efficiency.zip。
