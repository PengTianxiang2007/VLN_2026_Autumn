# RxR 冻结 Qwen Crossing 报警后 Astra 自主恢复，三例并行

从二选一去重、严格 JSON 版 Qwen Crossing 的 14 条报警中，按原 case 编号升序取前三条 C02/1825、C04/6858、C05/2978。GPU0 两个、GPU1 一个独立 Habitat；每例新建 GPT-6.2 Astra medium 会话，个人 CODEX_HOME 和 127.0.0.1:7892 代理。导航 seed 100。重放前缀到报警可用帧，Codex 自行决定是否回退、回到哪里和如何恢复；预算 240 动作。真实移动、方向变化、图像、父路径前缀和最终 Habitat 评分分别归档。只有这三例计入本次配对成绩。

[英文提示模板](prompt.txt)加上原始英文指令、报警前已评审的节点与区间图像、实际去重补图和已有英文进度译文。原轨迹未来帧、参考路线和目标位置不作为输入。使用独立输出目录记录逐例实际 prompt、图像索引、源码快照、提交、工具回执和配对成绩。启动命令为 `python3 -Bu scripts/run_rxr_qwen_alarm_astra.py launch`。[运行输出](../../../../outputs/recovery_ablation/rxr30/run_20261130_05_qwen_alarm_astra3/)。

本轮修复 Codex 多图参数后的英文提示词传递，使用标准输入。三条轨迹与历史附件保持相同。

Astra 使用该 Codex 发行版自带的 code-mode host 执行机器人 MCP 工具。

三例已同时进入真实 Habitat recovery 并取得各自机器人回执。启动监督 PID 2104689。启动核对后交后台。

最终 3/3 均已正式评分，当前 SR 3/3（100%）、平均 SPL 0.617073；同 episode、seed 100 配对原版 SR 0/3（0%）、平均 SPL 0，技术中断 0。

[Qwen 报警与 Astra 恢复八条配对回放](../run_20261130_06_qwen_alarm_astra5/exports/paired8_20261130_01/README.md)。
