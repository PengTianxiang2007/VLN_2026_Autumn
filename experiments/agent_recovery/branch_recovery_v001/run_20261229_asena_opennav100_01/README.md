# ASENA + MDW 并行监督 + Recovery 暂定版 v001 · OpenNav-100

2026-12-29 UTC。按用户要求在本机新增一个 ASENA 导航工作进程，与 [StreamVLN 轮次](../run_20261229_stream_opennav100_01/README.md)分别排队和计分。两版使用相同的 [100 个任务](episodes.txt)、导航 seed 100、监督 seed 2、MDW fixed10 异步监督、拟停屏障、V1 和单循环恢复。Sol high 直连，全程 500 步、最多 3 次干预，单次接管不限外部动作和工具次数。基于 97912868e306dab573976c3e703f0e7d714f5d62 及[暂定版锁定记录](../locked.json)，启动时另存工作区源码。

[原版 ASENA](../../../reproduction/asenavln_opennav100/run_20261212_01/README.md) 76/100（76%），含失败平均 SPL 0.706347。已核对所有任务的 ID、指令、场景和 seed。[原版配对索引](native.json)包含原始评分文件来源和哈希。运行进度只对同一批正式完成任务计算，未完成项不计分。无同条件 Sol 完全代走对照。

## 启动与监控

2026-12-29 10:33:08 UTC，独立调度进程已启动，等待本机空闲 GPU。由[本轮入口](pipeline.py)调用相同的并行监督、V1 复核、恢复交还与配对统计代码。每次仅运行一个 ASENA 导航工作进程和对应的 Qwen 监督服务。使用两张不同空闲卡，给已经排队的 StreamVLN 留出选卡空间。每个工作进程保持整模常驻，跨任务重置状态。故障记录不作为正式评分，已评分任务不重跑。

仓库根目录下的启动命令如下。密钥经隐藏输入传入，调度器在内存中保存，通过匿名管道交给导航进程。调度器已运行时无需再次启动。

```bash
source ../../../envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/branch_recovery_v001/run_20261229_asena_opennav100_01/pipeline.py
```

[动态统计](summary.json) 按正式配对 ID 更新。首条评分后生成 `paired.csv`，显示每条轨迹的原版与本版成功标记、SPL、接管动作数、耗时与策略。启动配置、源码快照、调度状态、模型日志与轨迹存入 `outputs/agent_recovery/branch_recovery_v001/run_20261229_asena_opennav100_01/`，其中 `status.json` 为调度进度。
