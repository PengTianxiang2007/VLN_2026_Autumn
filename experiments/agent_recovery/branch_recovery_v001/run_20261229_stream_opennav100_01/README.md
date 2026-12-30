# StreamVLN + MDW 并行监督 + Recovery 暂定版 v001 · OpenNav-100

2026-12-29 UTC。用户指定完整 100 条、StreamVLN 与 Qwen 同轨迹并行、在本机等待空闲卡。基于 97912868e306dab573976c3e703f0e7d714f5d62 与 [Recovery 暂定版](../locked.json) 的工作区源码，附加并行执行适配。沿用[原版 R2](../../evo_recovery_v002/reproductions/native_r2.json)和[任务顺序](episodes.txt)，100 条指令、ID 已核对。导航 seed 100，监督 seed 2，全程 500 步，最多 3 次干预，单次接管不限动作和工具次数，Sol high 直连。只对已评分 ID 配对，含失败求平均 SPL。未评分与技术中断单列。

## 同一条轨迹内的并行方式

[完整入口](../../../../scripts/run_parallel_branch.py)负责核对 100 条任务、模型版本和工作区源码，等待本机空闲卡对，启动常驻模型，在线执行并配对汇总。[并行适配](../../../../core/evo_recovery/parallel_branch.py)只改变调度及晚到报警的上下文，保留 [V1 复核](../../../../core/evo_recovery/alarm_review_once.py)和[单循环恢复](../../../../core/evo_recovery/branch_recovery.py)的策略与提示。

- StreamVLN 产生动作，MDW 每 10 步提交一次检查。Qwen 只看提交时冻结的画面、动作和记忆，检查期间 StreamVLN 继续执行。每个动作落地前轮询一次，若上个窗口仍在处理，在下个窗口或拟停前等它完成。拟停必须先完成该帧的 STOP 复核。
- 报警到达时暂停专家。独立记录观察帧、收到结论的帧和接管帧。晚到的报警保留原始窗口，使用真实暂停帧的图像、近期动作和完整已写入记忆。如果还有未经监督的动作，在 `unreviewed` 中列出，不伪造判断。当前窗口和上个窗口同时报警时只处理一次。
- V1 仅在复核为误报时直接放行，原专家未执行的动作不变。偏航或证据不足均进入同一恢复会话。原地改写和物理接管按可见性与指令歧义选择。接管期间暂停原专家，外部行动继续计入全局步数，不嵌套恢复。交还时按新指令重置专家，恢复并行监督。
- 使用同一队列，最多两组，每组独占两张已确认空闲的不同 GPU，整模常驻。通过逐题锁及正式提交记录防止重复计分。技术中断保留尝试记录，续跑跳过已评分项。每条题最多自动尝试两次，鉴权失败时停止分配任务。此处重试规则只处理技术中断，不限制单次接管的动作或调用次数。
- [配对汇总](summary.json)来自正式评分的唯一 ID 和相同 seed。首条评分后生成 `paired.csv`，包含原版、本版、接管次数及动作、接管到评分时间、报警延迟。没有同条件 Sol 全程代走记录，相关列为 NA。原版 R2 全集为 52/100，平均 SPL 0.455767，仅作历史背景。进度使用当前已评分子集配对。

## 启动与状态

从仓库根目录执行。Sol 密钥在隐藏提示中输入，调度进程仅经匿名管道交给本轮导航工作进程，不写入磁盘。调度器持有独占锁，已有同一轮调度时无需再启动。

```bash
source ../../../envs/activate-streamvln.sh
python -Bu scripts/run_parallel_branch.py \
  --run experiments/agent_recovery/branch_recovery_v001/run_20261229_stream_opennav100_01 --pairs 2
```

2026-12-29 09:19:00 UTC，已启动本机等待队列。三个并行调度测试通过，覆盖延迟报警、STOP 屏障和接管前按序合并窗口。原始日志、配置、源码和每条轨迹保存在 `outputs/agent_recovery/branch_recovery_v001/run_20261229_stream_opennav100_01/`，调度状态以其中的 `status.json` 为准。
