# C04 有 same 独立重跑

重复[上一轮 有 same 批次](../run_20261130_c04_previous_same_01/README.md)。本批重新提交每个窗口的图像，沿用该版原始提示词和实现、相同 GPU 1 常驻 Qwen3.8-27B-FP8、temperature 0、推理 seed 2、关闭 thinking。RxR 原版 C04（episode 6858），原导航 seed 100，F0–F99，16 组六张与末组四张。两组串行，先无 same 再有 same。带 same 版本从无参考图开始，后续 PREVIOUS 由本次实际选中图片推进。独立输出目录保留所有回执、耗时和哈希。工作树基线 ba9159f19ec19f688b71a63503e47a98e377c550，启动命令为 `python3 -Bm experiments.crossing_checkpoint.rxr_qwen_direct.run_20261130_c04_previous_same_02.run`。

## 重跑结果

17 次有效原答，3 组选帧，14 组 NONE；与上次原答逐窗一致 17/17。

| 窗口 | 上次原答 | 本次原答 | 本次参考帧 | 本次选帧 |
| --- | --- | --- | --- | --- |
| F0–F5 | NONE | NONE | — | — |
| F6–F11 | NONE | NONE | — | — |
| F12–F17 | NONE | NONE | — | — |
| F18–F23 | 4 | 4 | — | F21 |
| F24–F29 | 1 same | 1 same | F21 | F24 |
| F30–F35 | 1 same | 1 same | F24 | F30 |
| F36–F41 | NONE | NONE | F30 | — |
| F42–F47 | NONE | NONE | F30 | — |
| F48–F53 | NONE | NONE | F30 | — |
| F54–F59 | NONE | NONE | F30 | — |
| F60–F65 | NONE | NONE | F30 | — |
| F66–F71 | NONE | NONE | F30 | — |
| F72–F77 | NONE | NONE | F30 | — |
| F78–F83 | NONE | NONE | F30 | — |
| F84–F89 | NONE | NONE | F30 | — |
| F90–F95 | NONE | NONE | F30 | — |
| F96–F99 | NONE | NONE | F30 | — |

完整六帧窗口的请求中位数 0.7510 秒。当前版与配对原版的导航 SR、平均 SPL 均为“暂无，已评分 0 条”。

[本轮原答与计时](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_previous_same_02/calls.jsonl) · [对照统计](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_previous_same_02/summary.json)。
