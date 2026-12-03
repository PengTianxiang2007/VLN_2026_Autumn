# DeepSeek Flash max · Tool v2 五例并行计时

最终 5/5 个唯一 episode 均取得正式评分，R383 有一次技术中断后重试。max SR 2/5（40%）、平均 SPL 0.3690；上一轮 Tool v2 的有效 high 档 SR 2/5（40%）、平均 SPL 0.3858；同 seed 原版 SR 3/5（60%）、平均 SPL 0.5942。五个原会话和重试会话均记录为 max。GPU 1 已释放。

| Case | 正式结果 | 移动步数 | 启动到评分（秒） | 接管到评分（秒） |
|---|---|---:|---:|---:|
| R383（重试） | 成功，SPL 1.0000 | 0 | 150.77 | 116.09 |
| R393 | 成功，SPL 0.8448 | 19 | 238.97 | 206.96 |
| R109 | 失败 | 39 | 438.26 | 403.88 |
| R311 | 失败 | 92 | 497.82 | 465.33 |
| R165 | 失败 | 37 | 320.57 | 286.22 |

首批并行用时 950.91 秒。从首批发起到最后一次重试评分的墙钟时间 1151.38 秒（19 分 11 秒），包括中断与重试间隔。五次有正式评分的尝试从启动到评分平均 329.28 秒，接管到评分平均 295.70 秒；上一轮相同五例接管到评分平均 421.23 秒。R383 重试在报警位置原地 STOP 成功，首次中断的 221 步和耗时单列，不重复计入得分。[逐例成绩与计时汇总](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max5_01/final_summary.json)

重跑 R383、R393、R109、R311、R165，五进程并行。使用上一轮冻结的 Tool v2、Codex、Habitat worker、原始提示词、有效节点和报警位姿。在五份病例计划中仅将 effort 从 medium 换为 max。GPU 1，Habitat seed 100，接管移动预算每例 300。基础提交、源码哈希、冻结目录和输入记录在本轮 manifest.json 及各例 plan.json。

单例总耗时从启动该 worker 到检测到正式评分落盘，包含 Habitat 初始化和报警前缀重放。批次墙钟从启动第一个 worker 到检测到最后一个结果，使用单调时钟，轮询间隔 0.25 秒。比较上一轮时使用双方均有的 placement.json 至 result.json 时间差，即接管位姿核验完成到正式评分的用时。

```bash
python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max5_01/run.py --gpu 1 --output outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max5_01
```

初次五路并行产生 4 份正式评分。R383 在完成 221 个移动后遇到官方 Responses API HTTP 550 及流断开，内置重连两次后退出；该次耗时 950.91 秒，单独保留。四例的 max SR 为 1/4（25%）、平均 SPL 0.2112，同 seed 原版 SR 为 2/4（50%）、平均 SPL 0.4928。R383 从相同报警帧单独重试并独立计时，命令在上面的基础上增加 `--retry-case R383`，输出目录使用本次目录下的 `attempt_02`。
