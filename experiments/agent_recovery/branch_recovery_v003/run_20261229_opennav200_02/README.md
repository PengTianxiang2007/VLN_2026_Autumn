# Recovery v003 · OpenNav-100 双专家 200 条续跑

2026-12-29 UTC，基于 97912868e306dab573976c3e703f0e7d714f5d62 及工作区 v003。按用户要求放宽两阶段的通信和任务重试限制。延续[上段](../run_20261229_opennav200_01/README.md)的两个专家各 100 条、seed 100、MDW seed 2、Sol high 直连、每个专家两对 GPU。V1 复核、T2 取图、控制策略、任务步数与配对评分不变，已评分 ID 不重跑。

每次连接和发送的超时为 600 秒，读取超时 1200 秒。V1 和 Recovery 对暂时性故障各最多尝试 6 次，重试同一请求，不重复机器人动作。每题累计允许 6 次技术尝试，计入上一段的失败次数。网络故障不再令进程退出。只有连续 10 次意外退出且没有新增评分，才停止补充进程。鉴权和计费错误仍立即停止分配。单次接管和整轮实验无额外总时限。

2026-12-29 18:17:37 UTC，两个调度器启动。接续时已评分 20 条，StreamVLN 2 条、ASENA 18 条。上一段已停止领取新任务。10 条中断的任务重新可用，StreamVLN 116 在旧进程内收尾，两段共用该题的文件锁和评分结果。已结束的尝试通过相对链接保留，新的尝试写入本段目录。配对结果按专家、ID 和 seed 去重。

进程使用独立 tmux 服务 `ptx-v003-relaxed-1229`。在仓库根目录的两个会话中分别启动，密钥经隐藏输入传入。启动配置与源码快照、接续清单、状态和逐帧日志保存在 `outputs/agent_recovery/branch_recovery_v003/run_20261229_opennav200_02/` 下各专家的目录。每次重试在事件日志中记作 `api_retry`，包含阶段、尝试序号、原因和退避秒数。首次和后续工具调用使用相同的超时与重试设置。用户要求的放宽只涉及通信和技术中断处理。

```bash
source ../../../envs/activate-streamvln.sh
python -Bu experiments/agent_recovery/branch_recovery_v003/run_20261229_opennav200_02/pipeline.py --run experiments/agent_recovery/branch_recovery_v003/run_20261229_opennav200_02/streamvln --pairs 2
```

```bash
source ../../../envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/branch_recovery_v003/run_20261229_opennav200_02/pipeline.py --run experiments/agent_recovery/branch_recovery_v003/run_20261229_opennav200_02/asenavln --pairs 2
```

17 项离线测试通过，覆盖两个阶段分别在第 6 次成功、动作不重复及鉴权失败直接返回。统计包含前段已取得的正式成绩，详见 [StreamVLN](streamvln/summary.json) 和 [ASENA](asenavln/summary.json)。

## 已取消

2026-12-29 18:42 UTC，按用户要求取消两组队列，全部导航与监督进程已退出。停跑时正式评分 23/200。StreamVLN 1/3（33.3%，SPL 0.2528），原版 0/3（0%，0），T2 定版 0/3（0%，0），T2 自建 02b 为 1/3（33.3%，0.1904）。ASENA 与原版均 16/20（80%，0.7241），旧 V2 为 17/20（85%，0.7356）。取消时 StreamVLN 140、166 和 ASENA 70、166 在途，未计分。两组结果、尝试日志均保留，不自动续跑。
