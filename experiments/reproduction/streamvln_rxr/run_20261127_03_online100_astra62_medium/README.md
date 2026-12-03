# StreamVLN RxR-CE 英语 Guide 在线完整方法，100 条

提交时间 2026-11-27T17:55:09.149637+00:00。两卡分别处理 50 条。GPU0、GPU1 的原生 torchrun 启动 PID 分别为 2864141、2864142。两卡配置已核对，模型就绪与首条动作未跟踪。沿用上一批冻结的 100 个 episode 及双卡分配，使用独立输出目录。

从 2026-11-23 英语 Guide val_unseen 400 条原版记录中选择具有有限 SR/SPL 的任务，seed 2 按场景比例抽样，不按成败筛选。Habitat 配置 seed 100。同一场景的任务连续评估。冻结的任务与配对原版成绩见 [manifest.json](manifest.json)。

每次从 Habitat 原生起点 reset。StreamVLN 依据实时观测出动作。动作执行前以当前 RGB 进行 JEV v004 打分、v002 active 采样，在候选发布时按既有协议去重并检查相邻有效节点。STOP 或 500 步边界进行终止评审。确认偏航后在同一仿真状态从评审会话分支，向代理显式指定有效回退点，持续驾驶到任务结束，恢复预算 240 个移动或转向动作。评审和恢复均用 gpt-6.2-astra medium，经本机 7892。模型输入不使用历史轨迹或历史判定。Habitat 按实际完整轨迹评分。

启动命令为 `python3 -B scripts/run_rxr_online100.py submit`。本批次目录保留原生评估命令、按卡动作与逐帧 RGB、JEV、节点、偏航评审、恢复调用和评分。源码快照与实际 Git HEAD 见输出目录的 source_manifest.json、rxr_source.json 与 source/。技术异常单列。汇报时按 gpu0、gpu1 的 result.json 中已正式评分的唯一 episode 与 manifest 的同 seed 原版成绩配对，失败任务计入平均 SPL。

输出目录为 `outputs/reproduction/streamvln_rxr/run_20261127_03_online100_astra62_medium`。启动时完整方法及配对原版 SR、平均 SPL 均为暂无，已评分 0 条。

2026-11-28 用户缩量至共 50 条正式评分。沿用正在执行的两卡队列前缀，GPU0 到 20 条、GPU1 到 30 条后分别退出，后台控制登记于 cap50_ready.json。
