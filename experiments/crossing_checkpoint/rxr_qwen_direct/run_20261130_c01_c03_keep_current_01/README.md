# RxR30 C01–C03 六帧选点与独立双图去重

在冻结的 RxR30 清单上取 C01（837）、C02（1825）、C03（1504），原导航 Habitat seed 100。逐条使用原版采集的前视图与终止帧，沿用 C04 的时间顺序和不重叠六帧窗口，末组按实际张数提交。第一轮仅使用[带两条房间排除规则的英文提示词](../run_20261130_c04_rules2_en6_02/prompt_en.txt)。第二轮每次输入同一轨迹上一张与当前选中的图片，以[独立双图提示词](../run_20261130_c04_pair_only_01/prompt_en.txt)判断 same 或 different。由[C04 的原去重实现](../run_20261130_c04_pair_keep_current_01/run.py)产生有效节点，same 时前一个被当前帧替换，different 时保留两个。每条轨迹独立开始，首个选帧无需比较。

GPU 1 常驻 Qwen3.8-27B-FP8，temperature 0，推理 seed 2，关闭 thinking，单并发。工作树基线 ba9159f19ec19f688b71a63503e47a98e377c550；实际脚本、提示词、任务清单与去重程序哈希随本批 plan.json 保存。启动命令为 `python3 -Bm experiments.crossing_checkpoint.rxr_qwen_direct.run_20261130_c01_c03_keep_current_01.run`。

## 完成结果

| Case | episode | 轨迹帧数 | 六帧窗口（含尾段） | 原始候选数 | same 次数 | 去重后有效节点 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| C01 | 837 | 77 | 13 | 3 | 1 | F6、F42 |
| C02 | 1825 | 501 | 84 | 25 | 15 | F12、F24、F48、F67、F88、F114、F141、F195、F253、F279 |
| C03 | 1504 | 82 | 14 | 8 | 5 | F18、F38、F55 |

### same 替换明细

- C01：F5→F6。
- C02：F5→F12、F33→F42、F42→F48、F81→F88、F184→F189、F189→F195、F199→F204、F204→F210、F210→F217、F217→F227、F227→F232、F232→F245、F245→F246、F246→F253、F272→F279。
- C03：F11→F13、F13→F18、F29→F35、F35→F38、F53→F55。

共 36 个原始候选，去重后保留 15 个有效节点。 [完整节点及去重记录](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c01_c03_keep_current_01/summary.json)。各 case 子目录中的 selection.jsonl、comparisons.jsonl 保留逐次模型输入帧号、原答和耗时。当前版与配对原版的导航 SR、平均 SPL 均为“暂无，已评分 0 条”。
