# OpenNav100 六轮全量 RSI，Terra 接管与 Astra 轮间总结

2026-12-12 08:21:19 UTC 按用户要求停止 PID `2799034` 及其子进程。终止时处于第二轮复盘与第三轮首段导航并行阶段。未发布的 W2 为中间产物。原始结果保留。[停止时的快照](../../../../outputs/agent_recovery/opennav100/run_20261212_terra_fast_rsi6/stopped_by_user.json)

2026-12-12 06:31 UTC 启动。独立使用新 W0，保留旧实验与常驻模型。工作区基于 Git `85b1f9e5bc3c761b07554b3c90387851a56120be`，包含未提交的导航、接管与队列改动。见[启动源码快照](../../../../outputs/agent_recovery/opennav100/run_20261212_terra_fast_rsi6/source.tar.gz)。

## 设计

每轮从原始起点运行同一批 100 例，seed 100，首段 500 步上限。StreamVLN 整模常驻两张 GPU，Qwen 在线监督。每步记录 RGB-D、位姿和动作。未报警直接按原生指标评分。报警时保留本轮轨迹与实际交接帧。Terra 可以查看已有观测，最多接管 3 次，接管及交还后的总移动预算为 300。交还后优先在导航队列中调度。逐轮按相同 episode 与 seed 对照原版 SR 和全部已评分例的平均 SPL。

第 1 至 5 轮各取得 100 条正式分数后，分别由独立 Astra 会话结合本轮证据生成 W1 至 W5，保留 notes、skills 和 cases。同时开始下一轮的原生导航。新记忆未就绪时，有报警的任务停在该轮交接帧等待。发布完成并校验哈希后才派发接管，每例第一次接管时复制对应版本，此后沿用该例的私有工作区。第 6 轮结束后保留模型。

接管使用 `gpt-6.1-terra` high，总结使用 `gpt-6.3-astra` xhigh。两者都显式请求并核对 `serviceTier=priority`（`/fast`），禁止模型回退。原实验的 0.174.0 启动器请求 Astra 6.3 遇到 modelNotFound。总结改用 [codex-astra](codex-astra) 调用本机 0.177.3，已验证实际请求。运行中通过输出目录的 `astra_launcher.json` 指定同一路径。写入失败会重试三次以内，持续失败则记录 blocked，等待修复并更新启动器配置，保留排队任务。

## 启动与记录

从仓库根目录运行。后台会话为 `opennav100-terra6`，首次启动 PID 2799034，两路导航使用 GPU 6 和 4。按可用显存分配了 11 个模拟器接管位，并发上限 20。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-streamvln.sh
python -Bu experiments/agent_recovery/opennav100/run_20261212_terra_fast_rsi6/fast_run.py
```

[独立输出](../../../../outputs/agent_recovery/opennav100/run_20261212_terra_fast_rsi6/)中的 `cohort.json` 为样本清单，`status.json` 为实时队列与配对成绩，`round_N/summary.json` 为每轮完整结果，`round_N/memory_status.json` 记录总结进度。每例的 `attempt_*/bank.json`、`intervention_*/session.json` 和 `banks/W*/improver/session.json` 可核对实际版本、模型和服务等级。尚无六轮最终结论。
