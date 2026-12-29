# M192 异步监督，原版成功的 20 条

基于 85b1f9e 工作区，沿用 async10 的 StreamVLN、M192 与 PassiveEpisode，seed 100，监督 seed 2，预算 500，无 Recovery。跳过 OpenNav-100 已跑的前十条，按原顺序取 run_20261218_native_repeat_01/round2 中成功的前 20 条，见 ids.txt。本轮失败剔除，不补样。两个独立模型组交替取样，各 10 条，GPU 2/1 和 5/3 分别运行导航/监督，每个监督器只服务一个 policy。源码快照保存在 outputs/agent_recovery/evo_recovery_v001/run_20261221_async20_success_01/{a,b}/source。

仓库根目录分别执行 bash experiments/agent_recovery/evo_recovery_v001/run_20261221_async20_success_01/run.sh a 和 bash experiments/agent_recovery/evo_recovery_v001/run_20261221_async20_success_01/run.sh b 。仅统计两次均成功任务的耗时，使用同轮日志扣除 STOP 等待。

## 已完成 · 2026-12-21 16:57 UTC

20 条均再次成功，剔除 0 条。原版与异步版在选定样本内均为 20/20，平均 SPL 0.842338。按成功预筛，不能推断总体成功率。

同轮总耗时减去全部 review.wait_s 得到执行时间（含仿真与日志），仅加回 next_window 作为途中等待。next_stop 和 terminal 都不计入。逐条已核对。平均执行 21.54 秒，途中等待 9.92 秒，合计 31.47 秒。累计途中等待除以累计执行时间为 46.05%。途中等待中位数 5.90 秒。两组首条任务等待 36.86 秒和 47.14 秒，均保留。无接管或试读。

[逐条计时](success.csv) · [统计明细](summary.json) · [生成脚本](report.py)。JSON 中 previous_definition 字段只供核对上一轮口径，包含拟停时等待前一窗口的时间，本轮结果使用 window_s。两组正常退出，监督服务退出时各提示一个信号量清理警告，四张卡均已释放。
