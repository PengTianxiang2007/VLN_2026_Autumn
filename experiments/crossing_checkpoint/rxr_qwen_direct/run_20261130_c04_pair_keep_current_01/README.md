# C04 双图去重，same 时保留当前帧

沿用[第一轮已有选帧](../run_20261130_c04_rules2_en6_02/README.md)、[第二轮双图原答及提示词](../run_20261130_c04_pair_only_01/README.md)。每次与最近保留的节点比较。same 用当前帧替换上一帧，different 将当前帧追加到节点序列。两种结果的下一次参考帧都是本次当前帧。协议只更改结果处理，直接消费原有消息，不再次推理。

运行命令为 `python3 -B experiments/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_pair_keep_current_01/run.py`。原导航 seed 100，推理 seed 2，episode 6858。工作树基线 ba9159f19ec19f688b71a63503e47a98e377c550，输出记录程序及来源文件哈希。

## 结果

去重前 9 个候选，去重后 5 个有效节点：F17、F24、F30、F42、F78。依次被替换的候选为 F21、F65、F71、F75。复用全部 8 次比较，无新增模型调用。[逐项替换与保留序列](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_pair_keep_current_01/result.json)。当前版与配对原版导航 SR、平均 SPL 均为“暂无，已评分 0 条”。
