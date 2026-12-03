# RxR30 C04 全轨迹英文回退点判定

检查[当前直接选帧提示词](../run_20261130_c04_3to8_01/prompt_zh.txt)在失败轨迹 C04（episode 6858，RxR，原导航 seed 100）上的选帧行为。使用[本轮英文译本](prompt_en.txt)，沿用仓库[英文资格定义](../../../../core/codex_checkpoint_candidate_v006_1_en.txt)的局部独立可选支路口径。GPU 1 的常驻 Qwen3.8-27B-FP8，temperature 0、seed 2、关闭 thinking、单并发。每次独立输入最多六张连续前视图，按照片顺序编号，模型只返回一个编号或 NONE。从 F0 开始无重叠分组，最后不足六帧按实际长度送入，包括真实终止帧。每组仅接收照片和选帧提示词。

在仓库根目录执行 `python3 -B experiments/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_checkpoint_en6_01/run.py`。原始图像与 episode 读取自上一批记录的采集目录。工作树基线 ba9159f19ec19f688b71a63503e47a98e377c550。本轮新增脚本、英文提示词的实际哈希和窗口顺序保存在 plan.json。

## 完成结果

F0–F99 共 100 帧，16 组六张加末组四张。17 次请求均正常完成，均返回 NONE，模型选中的帧为空。六图请求中位数 0.707 秒。历史人工错选 F27 所在的 F24–F29 与确认 F34 所在的 F30–F35 也均为 NONE。F25 和 F28 原图中近处有两个并排的敞开门洞；仅凭这两帧无法确定两条通路稍后是否重合。提示词要求通向不同空间区域，当局部几何线索清楚而远端连通性不清楚时，证据界限可能导致保守判定。这是对提示词的解释；编号或 NONE 的输出不提供模型理由。已有中文抽样窗口和本批的分组也不相同，无法单独归因为语言。

[原始逐窗回答](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_checkpoint_en6_01/calls.jsonl) · [摘要](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_checkpoint_en6_01/summary.json)。本轮为离线回退点判定，当前版与配对原版导航 SR、平均 SPL 均为“暂无，已评分 0 条”。
