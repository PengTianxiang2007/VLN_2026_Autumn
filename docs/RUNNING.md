# 推理与验证

从 `/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn` 执行命令。
模型均使用既有权重和原生推理策略；入口没有 TTA、PRM 或在线更新参数。

先运行 `nvidia-smi` 查看分配与实时占用。下面 GPU 0 仅是示例。
统一入口默认拒绝已有计算进程的 GPU；只有协调后允许共享时才加 --allow-shared-gpu。

## R2R-CE 与 RxR-CE

```bash
python3 scripts/evaluate.py --backbone streamvln --benchmark r2r --gpu 0 --episodes 1
python3 scripts/evaluate.py --backbone streamvln --benchmark rxr --gpu 0 --episodes 1
python3 scripts/evaluate.py --backbone janusvln --benchmark r2r --gpu 0 --episodes 1
python3 scripts/evaluate.py --backbone janusvln --benchmark rxr --gpu 0 --episodes 1
```

每条命令完整运行一条任务，保留原传感器、提示词、历史、精度和动作队列。
统一入口对 R2R、RxR 和 OpenNav-100 使用每条任务 500 步上限，并在 `launch.json` 记录 `max_episode_steps`。
前进尝试、转向和 STOP 各计一步，到达上限由 Habitat 终止。ASENA 和 JanusVLN 的旧版独立评测曾使用不同上限，历史记录仍按当时协议解释。
成功退出与单条导航 success=1 是不同概念；验证不要求这一条导航一定成功。
去掉 --episodes 或指定 0 才是完整 val_unseen，不要在仅验证迁移时启动全集。

--dry-run 仅打印命令，不加载模型；--preflight-only 检查环境位置、数据链接与 GPU 条件。
--output 可指定新的空目录，默认结果在 outputs/<backbone>/<benchmark>/<UTC时间>/。
目录保存 launch.json、run.log、result.json、summary.json 和 validation.json。
出错时读取 run.log，不会自动重试或覆盖旧结果。

## V3-B 恢复评测

Recovery 期间 Qwen 继续更新记忆，监督记录保留原始判断，但不产生报警。交还后重新累计连续偏航次数，即使只改写了指令也一样。每 10 步的检查节奏不变，跨交还时刻的窗口只更新记忆。只有同一轮底层导航连续两个完整窗口均判偏航才触发行进报警。强模型判定误报后保留历史记忆，从下一次 Qwen 判断起重新累计两次连续偏航。专家提出 STOP 时仍立即独立判断。

工具参数错误会返回具体原因，模型可在同一会话中纠正。复核结论无效，或模型提前结束且尚未成功选择策略或交还控制权时，每个阶段最多追加一次提醒。补交期间只允许观察和提交该阶段的结果，已执行的移动不重复。自建 API 连续三次工具调用被拒时结束当前阶段。纠错仍未得到有效结果，或模型违规并行调用工具时，按策略失败计分，保留真实步数和接管记录，成功值和 SPL 均记 0，不追加 STOP，不重开该题。

自建 API 在执行阶段接受 `handoff` 后立即结束该会话，保存交还记录并恢复底层导航，省去额外的模型确认请求。被拒绝的 `handoff` 仍按上述规则纠正。

恢复动作须给导航专家保留最后一步。如果只剩这一步且模型未能提交有效策略或交还，系统跳过补问，在当前位置用接管前正在执行的指令重新启动专家。专家自行选择最后一个动作，不再触发接管。按环境实际结果评分，在决策记录和 `paired.csv` 中用 `budget_fallback` 标明原因，不能据此认定已返回路口或完成对齐。

网络断连、超时和临时 HTTP 错误优先重试当前请求。每次请求最多发送 6 次，切换线路也计入次数。达到上限时，根据最后一次实际请求的错误判断是否允许从起点重试。只有明确的临时故障才允许重试整题，每题最多尝试 6 次。无法归类的错误或评分未完整写入时暂停检查。

R2R 原版和恢复版都会跳过已耗尽尝试次数的任务，继续处理其他可运行的任务。只剩耗尽次数的任务时，调度器和监护程序停止派发，在 `status.json` 和 `watch.json` 中记录 `interrupted`、原因 `attempts_exhausted` 和各组的 `exhausted` 任务 ID。这些任务保持未评分状态。

从日志恢复网络中断记录时，使用该次尝试的 `start.json` 和失败轮次在 `turns.jsonl` 中的时间戳。分段耗时截至该轮失败，含中断总历时从首次尝试开始算到评分或统计时刻，包含等待重试的时间。缺少可靠时间戳时，对应字段在配对报表中标为 `NA`，在效率表中留空。

评测汇总在 `summary.json` 中分别列出 `policy_failures`、`technical_interruptions` 和 `blocked_interruptions`。新运行使用 [scoring_v2.json](../experiments/agent_recovery/branch_recovery_v003/scoring_v2.json) 固定评测代码版本，历史结果保留原协议。

## VLNVerse

```bash
python3 scripts/evaluate.py --backbone streamvln --benchmark vlnverse --gpu 0 --episodes 1 --preflight-only
python3 scripts/evaluate.py --backbone streamvln --benchmark vlnverse --gpu 0 --episodes 1
python3 scripts/evaluate.py --backbone janusvln --benchmark vlnverse --gpu 0 --episodes 1
```

模型与仿真分卡时使用 `--gpu 0 --sim-gpu 1`；这也是本次 JanusVLN 物理导航验证的配置。

默认 H1 physical 模式，25,000 physics ticks、500 warm-up ticks、640×480 RGB。
模型动作不额外截断，采用官方终止与评分规则。--mode flash 使用 500 ticks 的 flash
协议；两种模式的成绩分别记录，不能合并。可加 --sim-gpu 指定另一张已协调的 GPU。
JanusVLN 同卡要求 45,000 MiB 空闲显存，分卡要求模型 39,000 MiB、仿真 12,000 MiB；
StreamVLN 对应为 32,000 MiB 或模型 25,000 MiB、仿真 12,000 MiB。

结果在 outputs/vlnverse/<backbone>/results/<run_id>/，包含 run.json、分段日志、
progress.json、result.json、storage 中的 LMDB。子集任务清单也保存在该次输出内，
不会向共享数据目录写入新的验证数据。终端打印 RUN_ID；可加 --resume RUN_ID 续跑。
runner 只清理自己启动的子进程，完整恢复仍须检查原输出状态。

StreamVLN 完整场景五 seed 复现见 [scene250 方案](STREAMVLN_VLNVERSE_SCENE250.md)。
VLNVerse 入口支持 `--scenes SCENE_ID ... --seed N --run-id ID`；选择完整场景时必须保持
`--episodes 0`。`--resume ID` 会校验原有种子、scene 清单与标注内容。

## CPU 检查

```bash
python3 -m unittest discover -s tests -v
python3 scripts/check_environment.py --backbone streamvln --output outputs/checks/streamvln.json
python3 scripts/check_environment.py --backbone janusvln --output outputs/checks/janusvln.json
```

CPU 检查覆盖六路入口、真实源码导入位置、数据加载、场景/navmesh、权重分片与 metadata，
不加载完整权重或运行仿真。GPU 验证覆盖范围以 docs/VALIDATION.md 为准。
