# 重复偏航直接物理接管 · RxR-150

2026-12-30 UTC。用户要求 OpenNav-100 的两组都完成后，用同一新版继续上轮的 150 条。按旧批各自相同的 RxR-CE English val_unseen 150 条和顺序，StreamVLN、ASENA 各跑一次。沿用导航 seed 100、监督 seed 2、500 步、3 次干预、完整 MDW、全局最多 15 路 Recovery。第二次及以后确认 deviation 才跳过选择。继承 OpenNav 正在使用的 repeat.Agent、repeat.Episode、直连 API 路由和提示。每个仿真从头开始，按同专家、任务、seed 配对原版和自建 V3-B 暂定版。

运行入口为本目录下的 start.sh，--prepare-only 仅冻结配置。该次交接限定当前服务进程，队列不重启任何模型。每组 OpenNav 100 条正式评分并归还调度租约后就独立接续自己的 RxR-150，ASENA 不等 StreamVLN。等待和评测期间维持原 RxR D/E 已在任务领取处等待的仿真客户端暂停，四对服务及其原仿真现场保持，完成或异常退出后唤醒这些客户端。若需提前结束本批，在本次 outputs 同名目录放 halt.json，等待驱动归还。实际状态和进程号见 status.json，逐条记录和效率统计在各组及 efficiency 目录。

18:26:02 UTC 调度启动，18:32:36 UTC ASENA 完成 OpenNav 并接续 RxR-150。StreamVLN 仍在 OpenNav。输出目录的 handoff.json 记录原 D/E 任务领取处的等待进程，后续不得单独唤醒或抢占。首个准备目录后缀 preflight_guard 未跑任务。并行上限按 StreamVLN 8 路、ASENA 7 路划分。三版对照用本目录 compare.py，效率汇总见 outputs 同相对路径下 efficiency/。本轮启动使用以下命令。

~~~bash
bash experiments/agent_recovery/api_branch_v002/run_20261230_repeat_rxr150_01/start.sh
~~~
