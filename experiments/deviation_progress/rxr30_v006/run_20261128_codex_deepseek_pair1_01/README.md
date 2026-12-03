# DeepSeek Flash 直连 · C03 原版与精简输出版配对计时

取既有 RxR 离线轨迹的首例 C03（episode 1504，抽样 seed 2）。两个进程同时启动，各从独立新会话开始，组内逐次完成候选资格与去重、首节点进度初始化及区间偏航评审。遇首次报警或 END 即结束。沿用前次候选窗口、区间补帧和重试协议。

两组使用同一 Codex CLI、`--no-daemon`、`deepseek-flash`、medium、用户指定 DeepSeek 登录目录。子进程清除代理环境变量并设置 `NO_PROXY=*`，连接该配置的 `api.deepseek.com`。原版与[现有精简版](../run_20261128_codex_compact3_01/README.md)仅切换评审输出要求与相应 JSON 校验。Git 基线为 `27abd48`，实际源码快照及哈希随运行保存。

在仓库根目录运行

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu experiments/deviation_progress/rxr30_v006/run_20261128_codex_deepseek_pair1_01/run.py
```

[输出与分组日志](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_codex_deepseek_pair1_01/)保存每轮请求、回答、CLI 事件和耗时。阶段均值按通过校验的调用计算，整例墙钟包含重试。本次只评审离线轨迹，原版及精简版导航 SR、平均 SPL 均暂无，已评分 0 条。

## 完成结果

两进程于 2026-11-28 16:42:15 UTC 启动，精简版于 16:48:08 完成，原版于 16:50:45 完成，均正常退出。两版均在处理第 6 个原始候选后于 F64 首次报警，判定 F39 至 F59 区间偏航，回退目标均为 F39。依协议第 7 个候选未进入评审。

| 指标 | 原版 | 精简版 |
|---|---:|---:|
| 整例墙钟 | 509.659 秒 | 352.976 秒 |
| 候选资格与去重，平均每次 | 41.98 秒（6 次） | 29.83 秒（6 次） |
| 非零区间偏航判断，平均每次 | 62.85 秒（3 次） | 27.83 秒（4 次） |
| 全部成功调用（含初始化） | 11 次 | 12 次 |
| 失败尝试 | 0 | 0 |
| 有效节点 | F19、F39、F59 | F9、F19、F39、F59 |

精简版整例节省 156.683 秒（30.7%）。精简版多保留 F9 并多做一次区间判断，偏航阶段均值涵盖的区间不同。本轮只有一个 episode，两版均使用 Codex CLI。[逐阶段计时与退出状态](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_codex_deepseek_pair1_01/timing_summary.json)
