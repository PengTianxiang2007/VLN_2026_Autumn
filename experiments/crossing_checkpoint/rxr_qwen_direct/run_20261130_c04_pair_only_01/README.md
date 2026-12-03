# C04 冻结第一轮选帧后的独立双图比较

复用[无 same 版已完成的第一轮](../run_20261130_c04_rules2_en6_02/README.md)。在 RxR 原版 C04（episode 6858，导航 seed 100）上，把非空输出按时间排列；每两个相邻入选帧只发一次独立请求，首帧没有比较对象。无论比较结果如何，两帧均保留。请求仅包含 [英文比较提示词](prompt_en.txt)、PREVIOUS 和 CURRENT 两张原始前视 PNG。same 要求同一次局部选路，且 CURRENT 覆盖 PREVIOUS 所有可见支路。每对记录原答、输入哈希、请求和端到端耗时。

GPU 1 常驻 Qwen3.8-27B-FP8，temperature 0、推理 seed 2、thinking 关闭。工作树基线 ba9159f19ec19f688b71a63503e47a98e377c550，程序与提示词哈希、第一轮原答文件哈希和帧号保存在独立输出 plan.json。运行命令为 `python3 -B experiments/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_pair_only_01/run.py`。

## 结果

复用 9 个入选帧，独立比较 8 对，4 对 same、4 对 different。

| PREVIOUS | CURRENT | Qwen 原答 | 请求耗时（秒） |
| --- | --- | --- | ---: |
| F17 | F21 | different | 0.3277 |
| F21 | F24 | same | 0.2816 |
| F24 | F30 | different | 0.2697 |
| F30 | F42 | different | 0.2788 |
| F42 | F65 | different | 0.2769 |
| F65 | F71 | same | 0.2816 |
| F71 | F75 | same | 0.2834 |
| F75 | F78 | same | 0.2813 |

请求中位数 0.2814 秒，含读图组包中位数 0.2891 秒。当前版与配对原版导航 SR、平均 SPL 均为“暂无，已评分 0 条”。

[逐对输入与原答](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_pair_only_01/calls.jsonl) · [汇总](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_pair_only_01/summary.json)。
