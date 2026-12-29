# RxR 20 个失败报警案例的四轮 Codex 局部接管

从冻结的 RxR 英语 Guide 500 例中选取原版正式失败且触发报警的案例。79 个符合条件，其中 71 个有同 seed 的 Sol xhigh 全程接管正式记录。按 case 编号排序后，以种子 100 随机抽取 20 个，再按 case 编号执行。[冻结名单和对照成绩](selection.json)

每一轮均重放至各例原有的首次报警位置，以 Habitat seed 100 核对位姿和 RGB。Codex 使用本机 `codex-peng`、`gpt-6.2-sol`、`low` 和用户代理 17890。它观察、纠错并以剩余指令交还 StreamVLN。每次交还重置策略与 Qwen 监督段，后续报警可再次触发纠错。每例最多三次干预，共享 300 个移动步，按整条 episode 的原生 STOP、SR 和 SPL 评分。[原移交协议](../run_20261203_sol_handoff_remaining14_01/README.md)

W0 仅含基础说明。每轮 20 个 worker 分别取得同版工作区的私有副本，可以保存笔记、动作记录和通过原生动作接口执行的 JavaScript 技能。同一例后续干预复用该例的私有修改。轮末 improver 通过同一 Codex 启动器读取 20 条正式评分、交还记录、后续 StreamVLN 轨迹及 worker 文件，生成下一版工作区。共执行 W0 至 W3 四轮，中间发布三次。重启时复用正式评分和已发布版本，中断尝试单独保留。所有成功和失败案例每轮均参与。

在项目根目录执行以下命令启动或接续同一队列。固定使用 GPU 5 和 GPU 7，同一轮按清单交错分配，每条线 10 例。两路各有独立 Habitat 与 StreamVLN 实例。启动阶段共用一个本地 Qwen 27B 监督服务，该实例在两卡中可用显存较多的一张上运行，按层将权重卸载到主存并异步预取，上下文上限 16,384 token，单请求最多 8 张图。启动时的实际分卡和服务参数见运行目录的 service.json。两路都交齐本轮评分后才发布新的工作区。

```bash
python3 experiments/agent_recovery/rxr_harness_v001/run_20261210_codex_sol_low_handoff_rsi20_01/run.py start
python3 experiments/agent_recovery/rxr_harness_v001/run_20261210_codex_sol_low_handoff_rsi20_01/run.py status
```

[实时状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261210_codex_sol_low_handoff_rsi20_01/status.json) · [运行目录](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261210_codex_sol_low_handoff_rsi20_01/) · [启动及恢复程序](run.py)。每轮的 `summary.json` 列出正式评分、同例原版和 Sol 全程接管对照、各次接管步数与耗时。执行代码和 SHA-256 保存于运行目录。

12 月 10 日 17:59 的启动在混合 KV 缓存初始化时触发 vLLM 的 UVA 卸载断言，尚无正式评分。20:09 起改用同版本原生 prefetch 权重卸载，保存旧源快照和启动日志。

12 月 10 日 20:41（北京时间，第 1 轮已有 2 条正式评分），按用户要求增加 GPU 3 上的第二个 Qwen3.8-27B-FP8 实例。GPU 5 的 StreamVLN 在下一个监督段转向 GPU 3，GPU 7 的 StreamVLN 继续使用 GPU 7 的 Qwen。切换前已开始的监督段沿用创建时的端点。GPU 3 采用显存驻留权重，两个服务的权重、提示词、解码设置和 seed 相同。分段运行耗时包含当时部署条件下的排队与推理时间。[GPU 3 启动参数](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261210_codex_sol_low_handoff_rsi20_01/gpu3-bwkuyk03/service.json) · [请求分流记录](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261210_codex_sol_low_handoff_rsi20_01/gpu3-bwkuyk03/routing.jsonl)。

队列运行期间可用以下命令启动同一分流服务，GPU 3 的锁用于避免本实验重复启动副本。四轮结束后副本随队列释放。

```bash
/mnt/fdu/gezuhao/workspace/PengTianxiang/env/qwen27b-vllm/bin/python experiments/agent_recovery/rxr_harness_v001/run_20261210_codex_sol_low_handoff_rsi20_01/qwen_replica.py start
```

自第二轮起，每次进度与结果汇报均以当前轮已正式评分的 episode ID 和 seed 为准。对历轮取同批样本，逐例并列 SR 对应的成功或失败、SPL，分别汇总成功数、分母、成功率及含失败的平均 SPL，同时保留历史全程接管与原始 StreamVLN 的同批成绩。

北京时间 12 月 11 日 00:14，按用户指令停止实验并保留 GPU 上的模型。四轮分别已评分 20、20、18、0 条，R462 在途。调度器及两路导航已挂起，自动重试已关闭。
