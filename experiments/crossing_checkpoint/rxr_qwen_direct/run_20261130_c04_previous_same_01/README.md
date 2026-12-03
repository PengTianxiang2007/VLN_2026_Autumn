# C04 六图选帧与上一回退点支路比较

沿用[前一版本](../run_20261130_c04_rules2_en6_01/README.md)的 C04 失败轨迹、100 帧、16 组六帧和末组四帧、房间排除规则。上一轮保留的图片以 PREVIOUS 单独传入，不参与本组编号。若当前所选图与 PREVIOUS 是同一局部选路位置，且 PREVIOUS 可见的每条支路都能在当前图中对应上，在照片编号后加 same；当前图可以多出支路。首轮及尚无回退点时不提供参考图。NONE 继续保留原参考图；只要选出新图，即使标为 same，也记录其编号并以它作为下一组的参考图。每次保存实际参考帧、输入图片标签、哈希、原答、组内编号对应的真实帧与计时。

原导航 seed 100，episode 6858。GPU 1 常驻 Qwen3.8-27B-FP8，推理 seed 2、temperature 0、关闭 thinking，串行逐组调用。工作树基线 ba9159f19ec19f688b71a63503e47a98e377c550，实际脚本和[英文提示词](prompt_en.txt)哈希记录在 plan.json。启动命令为 `python3 -B experiments/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_previous_same_01/run.py`。

## 结果

17 组中 3 组选帧，2 次在编号后附加 same，14 组返回 NONE。

| 窗口 | 输入的 PREVIOUS | 模型原答 | 本组选中帧 | 请求秒数 |
| --- | --- | --- | --- | ---: |
| F0–F5 | — | NONE | — | 0.7343 |
| F6–F11 | — | NONE | — | 0.6722 |
| F12–F17 | — | NONE | — | 0.6668 |
| F18–F23 | — | 4 | F21 | 0.6707 |
| F24–F29 | F21 | 1 same | F24 | 0.8048 |
| F30–F35 | F24 | 1 same | F30 | 0.8042 |
| F36–F41 | F30 | NONE | — | 0.7530 |
| F42–F47 | F30 | NONE | — | 0.7624 |
| F48–F53 | F30 | NONE | — | 0.7562 |
| F54–F59 | F30 | NONE | — | 0.7498 |
| F60–F65 | F30 | NONE | — | 0.7395 |
| F66–F71 | F30 | NONE | — | 0.7471 |
| F72–F77 | F30 | NONE | — | 0.7533 |
| F78–F83 | F30 | NONE | — | 0.7441 |
| F84–F89 | F30 | NONE | — | 0.7479 |
| F90–F95 | F30 | NONE | — | 0.7470 |
| F96–F99 | F30 | NONE | — | 0.6077 |

16 个完整六图窗口（有上次选帧时额外附参考图）的请求中位数 0.7475 秒。当前版与配对原版的导航 SR、平均 SPL 均为“暂无，已评分 0 条”。

[逐次输入与原答](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_previous_same_01/calls.jsonl) · [入选与 same 对照](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_previous_same_01/summary.json)。
