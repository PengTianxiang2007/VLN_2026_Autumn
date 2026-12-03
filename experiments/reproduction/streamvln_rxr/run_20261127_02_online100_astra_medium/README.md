# StreamVLN RxR-CE 英语 Guide 在线完整方法，100 条

提交时间 2026-11-27T17:52:45.004992+00:00。GPU0 和 GPU1 分别处理 50 个唯一 episode，各加载一份 StreamVLN。后台队列 PID 分别为 2862076、2862078。GPU0 原生 torchrun 启动 PID 2862079，GPU1 原生 torchrun 启动 PID 2862080。登记状态为已提交，模型加载、首条动作和评分由后台执行。

从 2026-11-23 英语 Guide val_unseen 400 条原版记录中选择具有有限 SR/SPL 的任务，seed 2 按场景比例抽样，不按成败筛选。Habitat 配置 seed 100。同一场景的任务连续评估。冻结的任务与配对原版成绩见 [manifest.json](manifest.json)。

每次从 Habitat 原生起点 reset。StreamVLN 依据实时观测出动作。动作执行前以当前 RGB 进行 JEV v004 打分、v002 active 采样，在候选发布时按既有协议去重并检查相邻有效节点。STOP 或 500 步边界进行终止评审。确认偏航后在同一仿真状态从评审会话分支，向代理显式指定有效回退点，持续驾驶到任务结束，恢复预算 240 个移动或转向动作。评审和恢复均用 gpt-6-astra medium，经本机 7892。模型输入不使用历史轨迹或历史判定。Habitat 按实际完整轨迹评分。

启动命令为 `python3 -B scripts/run_rxr_online100.py submit`。本批次目录保留原生评估命令、按卡动作与逐帧 RGB、JEV、节点、偏航评审、恢复调用和评分。源码快照与实际 Git HEAD 见输出目录的 source_manifest.json、rxr_source.json 与 source/。技术异常单列。汇报时按 gpu0、gpu1 的 result.json 中已正式评分的唯一 episode 与 manifest 的同 seed 原版成绩配对，失败任务计入平均 SPL。

输出目录为 `outputs/reproduction/streamvln_rxr/run_20261127_02_online100_astra_medium`。启动时完整方法及配对原版 SR、平均 SPL 均为暂无，已评分 0 条。

本批已按用户修订的模型版本停止，切换时两卡均无正式评分。原始尝试保留。后续批次见 [GPT-6.2 Astra medium](../run_20261127_03_online100_astra62_medium/README.md)。
