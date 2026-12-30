# a_pilot · V3 提示迭代

2026-12-29 22:53 UTC 登记。A 以证据重建路线，按当前视角衔接原指令，关注已自行纠正、停止位置和重复交还。 [提示](../prompts/a.md)和[候选配置](candidate.json)固定。同一[实验协议](../README.md)，StreamVLN + MDW，seed 100，监督 seed 2，Sol high，default，至多 4 对空闲 GPU。pilot 组共 15 条，见[任务清单](episodes.txt)。

从仓库根目录运行 `bash experiments/agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/start.sh a_pilot`。同名 outputs 目录保存代码快照、运行元数据、工具与轨迹。

22:53 UTC 启动，四对常驻进程。22:54 UTC 已确认真实会话返回 gpt-6.2-sol high default，复核由模型主动指定帧号。

## 完成结果

2026-12-29 23:15 UTC 已完成，调度耗时 22.3 分钟。正式配对 15 条，技术中断 0 次。原版 7/15（46.7%），SPL 0.3660。T2 定版 8/15（53.3%），SPL 0.4211。首轮 V3 7/15（46.7%），SPL 0.3120。本组 9/15（60.0%），SPL 0.3328。相对原版救回 3 条，误伤 1 条。另见[逐例成绩](paired.csv)、[配对汇总](comparison.json)与[调度摘要](summary.json)。

38 次复核均有重复请求相同帧组，184 次复核取图中重复 63 次。平均每次复核 45.56 秒。部分交还指令把衔接语和保留的转向重复拼接，专家再次走到了同一位置。下一版加入图像显示说明，强调校对衔接后的完整路线。
