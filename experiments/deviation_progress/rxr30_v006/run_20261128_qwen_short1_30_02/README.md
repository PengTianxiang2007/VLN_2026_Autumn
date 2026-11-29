# Qwen27B · 二选一去重与偏航 JSON 修复后重跑 RxR 30 条

[RxR 30 条 Qwen 与 Codex 三方案偏航回放](exports/codex30_20261129_01/README.md)。

上一批 30 条中有 16 条因回答格式无效而被记为技术异常。这 16 条的最终尝试共有 24 次偏航区间请求返回 HTTP 200 和 `{}`，结束原因均为 `stop`。原请求使用 `response_format={"type":"json_object"}`，空对象符合这一格式。

本批使用 GPU1 的常驻 Qwen3.8-27B-FP8，在请求端向 vLLM 传入严格 JSON Schema。去重输出必填 `relation`，只允许 `same`、`different`。沿用[新版去重规则](../run_20261128_qwen_short1_30_01/dedup_prompt_zh.txt)，证据不足时保留两个节点。偏航仍使用[Qwen精简版1](../run_20261128_qwen_deviation_prompt3_01/qwen_short_v1_prompt_zh.txt)：初始化为 `consistent`，区间可以选 `consistent`、`deviated` 或 `uncertain`。前者须返回非空进度，后两者须返回 null。原有中文进度校验继续执行。

启动前使用相同图像、指令、历史进度、seed 和提示词重放两个曾返回空对象的请求。C02（1825）S06 返回 `uncertain` 和 null，用时 2.717 秒；C04（6858）S03 返回 `consistent` 和中文进度，用时 4.381 秒。两次均通过原应用层校验。[失败样本重放记录](../../../../outputs/deviation_progress/rxr30_v006/format_probe_bxufsb98/)

重新串行运行原来的全部 30 个 episode，每条从头产生去重、进度和偏航结果。seed 2，temperature 0，关闭 thinking，首次明确偏航即结束，否则审至最后有效节点。原有技术异常协议允许整例最多两次。任务为离线评审，当前版与原版导航 SR、平均 SPL 均暂无，已评分 0 条。

启动命令

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu experiments/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_01/run.py
```

基线提交 `27abd488`；实际源码、提示词和 schema 随[运行清单](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_02/plan.json)保存。[状态](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_02/status.json)与[逐条结果](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_02/results.json)由队列更新，结束后自动生成 [summary.json](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_02/summary.json)。

[30 条 Crossing 与均匀采样配对偏航回放](exports/paired30_20261129_01/README.md)。
