# 固定 20 例 RSI 续跑，第七至第十轮

接续[前六轮实验](../run_20261211_codex_sol_low_handoff_w0fail20_rsi6_01/README.md)。使用相同的 20 个 episode、seed 100、冻结报警位姿、StreamVLN、Qwen 和 gpt-6.2-sol（low）。总动作预算 300，最多三次局部接管。先用第六轮全部评分及轨迹从 W5 生成 W6，此后每完成 20 条再更新一次，直至第十轮 W9。新增 80 条正式评分，十轮合计 200 条。前六轮的评分和经验库以链接读取，新评分单独存放。

沿用双路调度。GPU 7 上有驻留模型，第一个六轮实验曾出现两次显存不足。本次分派新导航到 GPU 7 的可用显存门槛提高至 21,000 MiB，显存较少时继续使用 GPU 5 的双路运行。Qwen 继续使用 GPU 3、7。先载入 /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-streamvln.sh，再运行本目录的 run.py，使用项目 envs/streamvln/bin/python；health.py 与 progress.py watch 分别跟踪运行状态和逐例指标。

[逐轮逐例结果](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_w0fail20_rsi10_ext_01/progress.md) · [技术重试和调度记录](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_w0fail20_rsi10_ext_01/events.jsonl)。

[前九轮俯视地图、成绩曲线及逐版记忆库](exports/rounds_1_9/README.md)。

## 续跑结果

北京时间 2026-12-11 20:33 完成，新增 80/80，累计 200/200。第七至第十轮依次成功 16、16、15、15 条（各 20 条），平均 SPL 为 0.314、0.313、0.300、0.297。最后一轮 R130 首次成功，R327 由成功转为失败。同批原始 StreamVLN 为 0/20、平均 SPL 0.000，历史全程接管为 14/20、平均 SPL 0.307。结果衡量固定路线上的迭代。启动时已修复模型资源路径，确认四轮使用对应的经验库及同一组案例。
