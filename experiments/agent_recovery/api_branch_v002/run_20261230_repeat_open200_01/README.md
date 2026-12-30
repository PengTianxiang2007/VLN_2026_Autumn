# OpenNav-100 · 再次确认偏航直接物理接管

2026-12-30 18:32 UTC · [新版 RxR-150 分组接续](../run_20261230_repeat_rxr150_01/README.md)按每个专家自己的 OpenNav-100 完成时间交接。ASENA 已完成，18:32:36 UTC 使用原两对服务开始 RxR-150。StreamVLN 完成后接同一批 RxR，最后才归还给 RxR D/E。此前串行和整批交还安排已更新。[DualVLN 接入验证](../../dualvln_v001/run_20261230_integration_01/README.md)已跑通真实权重、双视角、局部动作和重置交还。

2026-12-30 17:47 UTC · [OpenNav-100 双专家并行](parallel/README.md)。用户已改为两组同时运行，StreamVLN 使用 4/7、6/1，ASENA 使用 0/2、5/3，全部模型保持常驻。ASENA 实际进度参看 parallel/status.json 和两组配对表。下文串行安排仅为历史记录。

2026-12-30 UTC。基于 629b6c5ad7301adf83c143c30d202ca40b24e584 和当前工作区新建独立实验。第一组 StreamVLN 100 条，全部正式评分后才启动 ASENA 100 条。两组复用[暂定版](../../api_branch_v001/locked.json)的相同 OpenNav-100 清单，导航 seed 100，监督 seed 2，全量 MDW，直连 Sol high，默认速度，最多 15 路恢复。单任务共享 500 步、最多 3 次接管。只在同任务第二次及以后的 deviation 复核结论时直接执行物理接管。uncertain 仍走标准恢复，false_alarm 原样放行，均不计入重复偏航次数。每条任务及每次技术重试从零开始计数。

## 交接

复用 RxR D、E 四对常驻进程。在各组下一个未领取的任务锁处等待，已领任务自然结束。只在原仿真无未归还的导航会话后借用该组服务。本轮在独立目录重新创建 OpenNav 仿真，原进程与导航、监督模型常驻。完成两组后交还原调度继续原 RxR。衔接记录在本次 outputs 的 handover 目录，运行日志和评分不写入旧任务。

## 实现与审计

[策略](repeat.py)只在当前任务累计第二次及以后的真实偏航时替换恢复调用。复核输入和普通恢复逐字复用[暂定版提示](b.md)。直接执行沿用本次复核的图像、工具结果和会话，使用[物理接管提示](direct.md)，不发送 select，也不向执行阶段提供 choose_recovery。仍由模型主动查图、判断走错的分叉、沿原路回退并对准正确出口。原有物理回退锚点检查移到 handoff 的 fork_frame，核对已查看过该历史帧，保留原物理接管的前进和对齐检查。交还后重启专家会话并保留未完成指令。此处的重复偏航仅由已收到的 deviation 判定，任务只在重试或更换 episode 时重新计数。报警和交还不重置计数。

两组的原版成绩、候选配置和任务 ID 复制自自建 V3-B 的 OpenNav-100，启动清单中的 navigation_prompts.direct、direct_execute_tools 与 direct_when 记录本次增量。[效率表](efficiency/README.md)按实际经过的阶段数审计。路由日志记录在每个 alarm 下的 routing.json，包含已确认次数和预期阶段。实际 API 请求在 turns.jsonl、usage.jsonl、http.jsonl 与工具日志中按报警和会话对齐。

## 本轮运行

仓库根目录使用以下入口。仅本次常驻进程交接使用 hold.py，内部核对实际运行的父进程、任务 ID 和模型。复现其他运行时需重新确认其服务归属，不重用本轮 PID。模型凭据始终从本地配置读取。

~~~bash
A=experiments/agent_recovery/api_branch_v002/run_20261230_repeat_open200_01
B=outputs/agent_recovery/api_branch_v002/run_20261230_repeat_open200_01
python3 -B "$A/prepare.py"
bash "$A/start.sh" --prepare-only
../../../envs/streamvln/bin/python -B "$A/tests/routing.py"
tmux -L ptx-v3b-repeat-1230 -f /dev/null new-session -d -s hold -c "$PWD" "umask 077; exec python3 -Bu '$A/hold.py' >'$B/hold.log' 2>&1"
tmux -L ptx-v3b-repeat-1230 new-session -d -s open200 -c "$PWD" "umask 077; exec bash '$A/start.sh' >>'$B/dispatcher.log' 2>&1"
~~~

17:20:35 UTC 起由 hold 会话在旧批下一条尚未领取的 StreamVLN 1477 与 ASENA 5175 上设置独立等待点。仅在之前不存在的 worker.lock 处创建命名管道，利用原驱动获取文件锁前的写打开操作等待，保留旧进程和所有模型。只有对应组的原仿真进程已全部等待且没有持有专家会话或 API 调用时，新驱动才接入。原服务目录只用于专家与监督模型访问，两个批次的任务队列、API 会话和评分目录独立。新仿真在同项目已持有且显存充足的 GPU 0、5 渲染。主程序只管理本批新仿真，不主动卸载原服务。

首个准备入口遗漏 pathlib.Path，未派发任何任务，保留在 preflight_172520。修正后 17:25:31 UTC 调度进程 1619431 开始等待接续。三组合成测试见 routing-test.log。实验完成后自动通知 hold 交还，原队列在相同锁上竞争领取未评分任务，待等待点本身评分后恢复为普通锁。若新任务异常中断，先保留服务等待本批续跑。人工交还前务必确认本批没有在使用原服务，再在本轮 outputs/handover 下创建 return 文件。交还后不可再次使用此次租约。保留完成时的两组逐条配对表、效率摘要和阶段审计。

17:27:52 UTC 旧批次已领到的 81 条全部评分，StreamVLN 67 条、ASENA 14 条。四对旧服务无在用导航会话，原仿真等待下一次领取。17:27:53 UTC 新调度借用两对 StreamVLN 服务，17:28:19 UTC 首批任务 11、70 进入导航，已观察到专家实际执行动作和监督事件。交接前后八卡计算进程一致。StreamVLN 导航 PID 1604878、1605459，监督 PID 1604936、1605563。ASENA 导航 PID 1616488、1616510，监督 PID 1616545、1617071。两组的启动顺序和 100 条唯一 ID 核验由 runner.py 执行，运行状态见 status.json。
