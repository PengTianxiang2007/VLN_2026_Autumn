# GPU1 Qwen27B 回退点去重输出格式配对计时

已登记。跟随 [DeepSeek 五对实验](../run_20261128_deepseek_dedup_prompt5_01/README.md)，复用实际的 5 个窗口、两版完整 prompt、图像、相同顺序和计时函数。DeepSeek 的 10 次调用完成后，GPU1 的 10 次调用依次进行。每个模型每个窗口每版各一次。目标是统计本地服务在两种输出格式下的端到端时间与判定变化。

GPU1 为项目已有 Qwen3.8-27B-FP8，服务父进程 4141183，GPU 引擎 4144557，模型别名 `route53-qwen27b`，本地 49049 端口。服务最大上下文 131072，每次最多处理 1 个请求。沿用 RxR 本地请求参数 seed 2、temperature 0、top_p 1、关闭 thinking、max_tokens 8192、JSON。计时含原请求构建、API 往返与校验；vLLM 累计计数前后恰好增加一条完成记录时另记首 token、排队及解码计时。冻结运行入口 [run.py](run.py)，Git 基线 `27abd48839c66f95605d59451c5bfbc19d2cb737`。服务为原有常驻进程。

从仓库根目录启动，产物在 `outputs/deviation_progress/rxr30_v006/run_20261128_qwen_dedup_prompt5_01/`。

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu experiments/deviation_progress/rxr30_v006/run_20261128_qwen_dedup_prompt5_01/run.py
```

## 完成结果

2026-11-28 15:41:51 UTC 完成，10/10 次 HTTP 200 且通过各自的 JSON 校验。原版 5 次累计 84.146 秒，均值 16.829 秒，中位数 14.627 秒。精简版累计 6.968 秒，均值 1.394 秒，中位数 1.385 秒。总耗时减少 77.178 秒（91.72%），原版用时为精简版的 12.08 倍。5/5 对均变快，三分类和去重动作均一致，其中 2 对为 same、3 对为 different。

| 窗口 | 原版秒 | 精简版秒 | 原版判定 | 精简版判定 |
|---|---:|---:|---|---|
| C14 F0→F7 | 20.910 | 1.278 | same | same |
| C14 F7→F15 | 14.627 | 1.497 | different | different |
| C14 F35→F43 | 14.468 | 1.385 | different | different |
| C14 F75→F82 | 13.894 | 1.616 | different | different |
| C16 F0→F7 | 20.247 | 1.192 | same | same |

可见输出总数从 1413 降到 33 tokens。vLLM 10 次测量均只有一次请求计数增量。首 token 中位数为原版 1.063 秒、精简版 0.995 秒，解码中位数为原版 13.491 秒、精简版 0.313 秒。按完整响应记录计算，首个原版请求的首 token 用时 5.161 秒，计入总耗时和中位数。样本来自 2 条冻结轨迹，由同一运行各测一次，未另行人工判真或评测导航。

[逐次耗时、服务计数和判定](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_dedup_prompt5_01/calls.json)。
