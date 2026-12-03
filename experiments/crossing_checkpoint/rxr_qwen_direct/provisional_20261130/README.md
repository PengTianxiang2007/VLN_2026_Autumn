# RxR 回退点判定暂定版（2026-11-30）

状态为**暂定版**。适用于 RxR 前视轨迹的回退点识别与去重。评审使用 Qwen3.8-27B-FP8，temperature 0、推理 seed 2，关闭 thinking。

1. **选点。** 按时间顺序把前视图切成不重叠的六帧窗口，末组按实际张数提交。每个窗口独立评审，判断当前位置能否选择通往不同空间的支路。只看到一个房间内部，或仍在房间内且只能确认一个出口（即使能透过它看到其他空间），均排除。每组选出最清楚的一张，输出组内编号或 `NONE`。[第一轮英文提示词](../run_20261130_c04_rules2_en6_02/prompt_en.txt)
2. **独立比较。** 首个候选直接保留。此后每次取最近保留节点的图作 `PREVIOUS`，本轮入选图作 `CURRENT`。两者位于同一局部选路位置，且 `CURRENT` 可对应 `PREVIOUS` 中每一条可见支路时，判为 `same`；当前图可以多看到支路。其他情况判为 `different`。[第二轮英文提示词](../run_20261130_c04_pair_only_01/prompt_en.txt)
3. **维护节点序列。** `same` 用当前帧替换前一帧，`different` 追加当前帧。两种情况都以当前帧作为下次比较的参考。第一轮返回 `NONE` 时跳过比较，沿用最近保留节点。[去重实现](../run_20261130_c04_pair_keep_current_01/run.py) · [两阶段运行入口](../run_20261130_c01_c03_keep_current_01/run.py)

## 冻结文件

| 文件 | SHA-256 |
| --- | --- |
| 第一轮英文提示词 | `c71435acebefee044b4976392388779d71b80b31ea078ed68ed563cd6389c20b` |
| 第二轮英文提示词 | `80f0669035029311ffcaa7a2474fafc53b36212b972d8809127f8db362eea97e` |
| 去重实现 | `60b045cd60892a383c7b8d7ea714af968d91a9a29e51c3a05af2a65e0dc8f97e` |
| 两阶段运行入口 | `e5645406cd98c9e525f682ab18129aaabb7775cc7021e2482fdeae4dcf37952a` |

原始运行使用 RxR30 中 C01–C04 的原版 StreamVLN 轨迹，Habitat seed 100。离线识别记录见 [C01–C03](../run_20261130_c01_c03_keep_current_01/README.md) 和 [C04](../run_20261130_c04_pair_keep_current_01/README.md)。
