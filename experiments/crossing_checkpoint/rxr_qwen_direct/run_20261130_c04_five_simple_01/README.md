# RxR30 C04 五张单帧回退点判断

沿用[F29 的英文短提示词](../run_20261130_c04_f29_simple_01/prompt_en.txt)，由 GPU 1 常驻 Qwen3.8-27B-FP8 对用户指定的 F23、F29、F43、F75、F78 各独立判断一次。原导航 episode 6858，seed 100。推理 seed 2，temperature 0，关闭 thinking，仅限 YES 或 NO。F29 重新请求模型。工作树基线 ba9159f19ec19f688b71a63503e47a98e377c550，实际脚本、提示词与图像哈希保存在本批 plan.json。运行命令为 `python3 -B experiments/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_five_simple_01/run.py`。

## 完成结果

5/5 返回 YES。F29 与前次一致。这五帧没有独立资格真值。

| 帧 | Qwen 原答 | 请求秒数 |
| --- | --- | ---: |
| F23 | YES | 0.2635 |
| F29 | YES | 0.2119 |
| F43 | YES | 0.2304 |
| F75 | YES | 0.2255 |
| F78 | YES | 0.2241 |

单次请求中位数 0.2255 秒。[逐次原答](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_five_simple_01/calls.jsonl)。当前版与配对原版导航 SR、平均 SPL 均为“暂无，已评分 0 条”。
