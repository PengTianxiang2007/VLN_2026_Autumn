# Codex 精简版三轨迹重新运行与计时

根据用户重新启动指令，C03（1504）、C04（6858）、C14（7076）从新会话开始串行运行。复用[前一轮精简版](../run_20261128_codex_compact3_01/README.md)和[既有原版](../run_20261127_04_astra62_10/README.md)的选择与终止协议，每条遇首次偏航即结束，否则审到 END。RxR 英语 Guide 的既有离线图像，原样本 seed 2。本次不计导航 SR/SPL。

模型为 gpt-6.2-astra medium，使用用户指定的登录目录和 CLI，代理 127.0.0.1:7892。基线提交 `27abd48839c66f95605d59451c5bfbc19d2cb737`；实际工作树和源码哈希保存于同名 outputs 的 `source/` 与 `plan.json`。逐次保存 CLI 总耗时，区分会话初始化、资格与去重、首节点进度初始化、非零区间偏航及终点观测。每轮 CLI 输出按行透传，`event_timing.jsonl` 使用单调时钟记录本地观察到的启动、thread.started、turn.started、回答事件、turn.completed 和退出。不能用这些客户端事件单独测量网络、服务端排队或首个生成 token 的时间。阶段均值按完成且通过校验的调用计算。另记异常尝试、每条墙钟与批次墙钟。

启动命令：

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu experiments/deviation_progress/rxr30_v006/run_20261128_codex_compact3_02/run.py
```

## 前两条完成并按用户要求结束

本轮最终范围为 C03、C04，两条均已完成。处理收尾指令时队列已进入第三条 C14，已核对归属并停止其调用和调度器。C14 已提交两个候选判断，尚无已提交的区间判定，这部分单独保留在原始日志中。以下统计只取前两条。[状态与停止记录](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_codex_compact3_02/limit.json)

| 轨迹 | 精简版评审墙钟 | 历史原版评审墙钟 | 首次报警帧／回退目标，两版相同 |
|---|---:|---:|---|
| C03 · 1504 | 424.792 秒 | 421.394 秒 | F54／F39 |
| C04 · 6858 | 739.526 秒 | 847.260 秒 | F99／F86 |

按评审开始至评审完成这一共同边界，精简版合计 1164.318 秒，原版 1268.654 秒，少 104.336 秒（8.2%）。C03 两版有效节点均为 F19、F39、F49，C04 均为 F16、F36、F46、F78、F86。

14 次资格与去重精简版平均 38.899 秒、原版 37.954 秒；10 次非零区间偏航判断精简版平均 41.087 秒、原版 52.743 秒。两版各 29 次成功调用，含初始化和终点观测，无失败尝试。精简版从 CLI 启动到 thread.started 平均 21.245 秒，从 turn.started 到 turn.completed 平均 14.081 秒。原版采自历史批次，未测相同的事件分段。

[逐阶段、逐轨迹计时](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_codex_compact3_02/timing_summary.json)。
