# 冻结专家试读隔离检查

2026-12-16 UTC。85b1f9e 加本地 v001、ASENA 适配和 StreamVLN 的 on_plan 回调。OpenNav100 episode 469，seed 100。只看原生动作块边界，在同一前缀插入隔离试读，对照不插入时的输出。每次最多执行五个原生动作，不提交 STOP，不计入导航评测。无远程服务或复盘。每个专家分别常驻一个进程，检查结束退出。

从仓库根目录激活对应环境后执行 `python -B experiments/agent_recovery/evo_recovery_v001/run_20261216_adapters_01/check.py asenavln 6`，另一环境参数为 `streamvln 4`。卡号按空闲情况指定。输出位于同名 outputs 目录。

## 结果

2026-12-16 06:27 UTC 完成。两位专家各自执行相同起点的控制组与试读组。走完第一个动作后插入隔离试读，再沿原队列执行至首次重新生成。两个组均完成 4 步原生右转，比较第 0 到 4 帧的 5 份完整提案，包含队列尾部和下一次生成。ASENA 的 5 份全部一致，StreamVLN 的 5 份全部一致。两位专家主状态摘要在试读前后相同。两个进程均已退出，GPU 6 和 4 上的本次进程均已释放。

本检查 B 使用原文，C 仅规范化尾部空格，可能与原文完全相同。ASENA 的 D 使用相同文本并补入真实第 0 帧，实际采样为 [0,1]，B 和 C 为 [1]。StreamVLN 仅测 B 和 C。试读不提交动作。该检查只验证短前缀状态隔离，不验证剩余指令改写质量、长期缓存稳定性或接管收益。未向远端发送请求。

[ASENA 记录](../../../../outputs/agent_recovery/evo_recovery_v001/run_20261216_adapters_01/asenavln/matched.json) · [StreamVLN 记录](../../../../outputs/agent_recovery/evo_recovery_v001/run_20261216_adapters_01/streamvln/matched.json)。各自的 probes/events.jsonl 保留实际试读提案。
