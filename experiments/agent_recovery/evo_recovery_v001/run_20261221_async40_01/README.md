# 异步监督追加 40 条，成功任务计时

基于 85b1f9e 工作区，沿用 async10 的 StreamVLN、M192 与 PassiveEpisode，seed 100，监督 seed 2，预算 500，无 Recovery。OpenNav-100 第 11–50 条见 ids.txt。两个独立模型组按顺序交替取样，各 20 条，GPU 2/1 和 5/3 分别运行导航/监督，每个监督器只服务一个 policy。源码快照保存在 outputs/agent_recovery/evo_recovery_v001/run_20261221_async40_01/{a,b}/source。

仓库根目录分别执行 bash experiments/agent_recovery/evo_recovery_v001/run_20261221_async40_01/run.sh a 和 bash experiments/agent_recovery/evo_recovery_v001/run_20261221_async40_01/run.sh b 。仅统计正式成功任务的耗时，使用同轮日志扣除 STOP 等待。
按用户更新在加载阶段终止，已评分 0 条。改用 run_20261221_async20_success_01。
