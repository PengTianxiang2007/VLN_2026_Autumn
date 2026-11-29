# Qwen精简版1 · GPU1 串行评审 RxR 30 条冻结轨迹

已完成 30 条，14 条有效，其中 8 条报警、6 条未报警。另 16 条技术异常。[14 条有效轨迹在线回放](http://134.175.18.101/vln/rxr_qwen27b_short1_valid14_20261128_01/index.html) · [导出记录](exports/valid14_20261128_01/README.md)

本轮在 GPU1 的常驻 Qwen3.8-27B-FP8 服务上，按[原版串行批次](../run_20261128_qwen30_serial_01/README.md)的相同 30 个 episode、顺序与 seed 2 重跑。每次一个模型请求，temperature 0、thinking 关闭。所有去重与偏航结果重新产生，逐条使用本轮生成的节点、进度和回退锚点。

去重使用[五对短输出实验](../run_20261128_qwen_dedup_prompt5_01/README.md)冻结的单字段 relation 提示词，首次候选和间隔大于 8 步仍执行原规则。首节点初始化与区间评审使用[Qwen精简版1](../run_20261128_qwen_deviation_prompt3_01/qwen_short_v1_prompt_zh.txt)，返回 verdict 和中文 semantic_progress。延续原版首个明确偏航即停、不追加终点、技术异常整例最多两次的协议。无效回答计技术异常。原版对照复用历史结果。

当前入口已切换为[二选一去重提示词](dedup_prompt_zh.txt)。确认全部分支对应时返回 `same`，其余返回 `different` 并保留两个节点。后续从仓库根目录用以下命令启动时，结果写入 `run_20261128_qwen_short1_30_02`。已发起的 `_01` 使用启动时冻结的三选一提示词。

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu experiments/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_01/run.py
```

Git 基线为 `27abd488`。实际执行代码、提示词、输入清单哈希见[运行清单](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_01/plan.json)。[状态](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_01/status.json)记录当前 episode 和尝试次数，[逐条结果](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_01/results.json)随进度更新。队列结束后生成两版均有效的配对统计。本轮为离线检测，两组导航 SR、平均 SPL 均暂无，已评分 0 条。
