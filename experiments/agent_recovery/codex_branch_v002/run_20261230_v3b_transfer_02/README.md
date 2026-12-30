# V3-B 共享导航专家与并发 Codex

2026-12-30 UTC 登记。用户要求复核确认恢复后让导航专家服务其他任务，新指令交给空闲同类专家。保留[原 400 条](../run_20261230_v3b_transfer_01/README.md)的任务清单、V3-B 提示、模型、三轮协议及所有已评分记录。未评分任务从各自的正式起点开始。版本基于 97912868e306dab573976c3e703f0e7d714f5d62 和当前工作区，新调度代码在 [scripts/v3b_pool](../../../../scripts/v3b_pool/)，每组另存 launch.json 和 source。原版参考、配对评分、轨迹和统一进度仍在前批的同名目录，便于核对切换前后的全部 400 条。本次为运行中切换，计算速度时分开统计两段。

## 调度与观测

导航 seed 100，Qwen4 完整版 MDW seed 2，正常每 10 步并行监督，STOP 同步。共享 500 步、最多三次恢复，单次接管不增加动作限制。Codex-peng 使用 gpt-6.2-sol high 普通速度和原代理。复核中保留专家，误报沿用原动作。偏航和证据不足才释放专家。每条任务保留自己的 Habitat 实例、MDW 状态、动作计数和会话。恢复后优先申请同一组的任一空闲常驻专家，从真实位置和新指令开始新的导航会话。ASENA 与 StreamVLN 各自独立。原生传感器只供导航使用。

最多四对常驻模型，每对配 2 或 3 个独立仿真进程，全局共至多 10 个。每条报警从复核到交还使用同一个 Codex 进程，结束即退出。上限随真实需求使用，不保证始终有 10 路调用。收到明确 429 或额度信号时记录信号，收紧新会话并冷却 60 秒，不打断现有会话。安静 5 分钟且有成功轮次后逐步恢复，硬性账号或额度失败保留原暂停机制。按每轮开始时的并发数和阶段统计耗时，慢请求单独观察。系统故障仅按原策略重试未评分任务。

原 400 条 outputs 下的 concurrency.json 为并发与限流快照，scheduling.jsonl 为事件流。各 attempt 下 events.jsonl 的 expert_released 与 expert_acquired 标记实际交还。新调度目录保存 before.json、transition.json、dispatcher.log 和代码快照。配对口径与原批一致，不重复计算已评分 ID。后续[追加 600 条](../run_20261230_v3b_rxr_de_02/README.md)继续等原批完整评分。

## 本次启动

原调度 PID 1127987，独立 tmux 服务 ptx-v3b-pool-transfer-1230。drain.py 只向指定前批发出任务间暂停信号，等在途任务自然结束后核对已评分清单并接续。原批全已完成时不重启。以下命令在仓库根目录运行一次。

~~~bash
A=experiments/agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_02
AO=outputs/agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_02
bash "$A/start.sh" --prepare-only
tmux -L ptx-v3b-pool-transfer-1230 new-session -d -s migrate -c "$PWD" "umask 077 && exec python3 -Bu '$A/drain.py' 1127987 >>'$AO/drain.log' 2>&1"
~~~

### 切换记录

2026-12-30 06:24:20 UTC 启动交接。旧调度检查批次级暂停文件，但旧导航进程只在领取下一条任务前检查各组自己的暂停文件。06:25:58 UTC 由同一 tmux 服务的 boundaries 会话运行下列补充命令。仅等待切换的辅助进程在交接标记存在期间暂停，导航与监督不会收到中断信号。已领取的任务自然结束后清除本次新建的各组标记，保留原调度状态与切换前逐条 attempt 清单。

~~~bash
tmux -L ptx-v3b-pool-transfer-1230 new-session -d -s boundaries -c "$PWD" "umask 077 && exec python3 -Bu '$A/boundaries.py' >>'$AO/boundaries.log' 2>&1"
~~~

在 StreamVLN 环境运行 test_v3b_pool 与 test_prompt_branch 共 7 项定向测试，通过误报保持、非明确放行时主动移交、跨常驻专家接续、不同模型隔离、优先级、StreamVLN 传感器重新定位与帧号、并发上限和模拟限流检查。测试使用受控的模型响应，实际吞吐和限流风险以在线数据为准。

06:29:16 UTC 原进程已全部自然退出，321 个已有评分的任务 ID、所属分组和原始 attempt 均记录于本目录同名 outputs 下的 before.json。原版 100 条 ASENA OpenNav 已完成，StreamVLN RxR F 剩 7 条，ASENA RxR F 剩 72 条。共 79 条未评分。切换时例行输出中的 interrupted 表示调度交接，原 321 条没有技术中断。06:29:17 UTC 共享调度取得原任务表，06:29:26 UTC 分到首对空闲卡。新代码在原分数表中继续追加，任务进入时按原来的 seed 和 ID 去重。
