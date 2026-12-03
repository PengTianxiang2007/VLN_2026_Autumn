# RxR 380 条无规则版报警抽样回放

从前 200 条与追加 180 条合并的 114 条报警中，以 seed 20261202 按 case 编号排序后等概率无放回抽 20 条。样本、episode 和来源见 [sample.json](sample.json)。沿用 R007 标注模板，复用已有轨迹与评审。

[在线回放](http://134.175.18.101/vln/rxr380_no_rules_alarm20_20261201_02/index.html) · [离线单文件](../../../../../../outputs/deviation_progress/rxr30_v006/run_20261201_remaining180_action_rules_gpu0_01/exports/no_rules_alarm20_380_01/index.html) · [发布回执](../../../../../../outputs/visualization_publishing/publish_20261201_170701_195301/publication.json)。

20 条共 3,868 帧。15 条首次报警后有下一有效节点，5 条在终止帧首次报警。原版成功 3/20（15%），平均 SPL 0.0562。检测评审只读取同一原始轨迹，未生成新的导航评分。样本只来自报警任务。选择任务时会显示原版成功或失败，默认定位至首次报警帧。

导出时对照原始逐轮调用、去重结果和正式评分。用 StreamVLN 环境运行本目录的 `media.py` 生成报警高度的底图和逐帧图像，再用 `python3 -B build.py` 构建双语回放。模板入口 SHA-256 为 `e1e99e1e5c45b1eca7f34d97c4ccea79fb94663c4914d62d728923129a6dd397`。导出时仓库提交为 `ba9159f19ec19f688b71a63503e47a98e377c550`，本目录保留实际导出脚本、翻译及固定清单。

本地浏览器核对 20 条任务的 RGB、俯视底图、默认报警帧、评审区间和中文内容，抽查 R082 的 English 切换、原版成功标识及红线开关。在线源为 [online/index.html](../../../../../../outputs/deviation_progress/rxr30_v006/run_20261201_remaining180_action_rules_gpu0_01/exports/no_rules_alarm20_380_01/online/index.html)，离线 RGB 640×480，在线 RGB 320×240。发布于 2026-12-01T17:07:11.770347+00:00，共 458 个文件，全部远端哈希通过，公网入口 HTTP 200。在线入口 SHA-256 为 `5f310dba24920e32540764b4755e12b1aeeeaa8b4c5fcfdda3154db37569dd89`。

发布前对本项目旧回放中 444 张逐字节哈希相同的图片改用硬链接，累计回收约 208.5 MiB，保留各自的路径。首次传输时空间再次不足，已清理该次传输的残包并使用新的发布目录。
