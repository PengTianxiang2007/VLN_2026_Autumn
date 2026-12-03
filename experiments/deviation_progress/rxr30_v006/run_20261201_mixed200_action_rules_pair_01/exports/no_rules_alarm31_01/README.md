# 随机 200 条中无规则版报警的 31 条失败轨迹

范围固定在两版共同完成 149 条时的快照（77 条原版成功、72 条失败）。从中选中原版失败且无规则版曾输出 OFF_ROUTE 的全部 31 条。[冻结清单](cohort.json)。

沿用 RxR30 显式判定页面。地图的红色轨迹从模型输出 OFF_ROUTE 的有效节点 B 开始，沿实际逐帧位姿画到去重后的下一个有效节点，包含按协议追加的终止帧。18 条有下一节点；13 条在终止节点报警，只标报警点。打开或切换案例默认位于报警帧，右侧为原始指令，地图上方为当前语义进度。保留历史离线归因、参考路线、原视频帧、选点和去重细节。

[离线 HTML](../../../../../../outputs/deviation_progress/rxr30_v006/run_20261201_mixed200_action_rules_pair_01/exports/no_rules_alarm31_01/index.html) 的 SHA-256 为 `041b1b3d41a162b417820393fd48cd09cba75fcacfcd622d28305a2f2cfa6644`。在线源文件为 [no_rules_alarm31_01/online/index.html](../../../../../../outputs/deviation_progress/rxr30_v006/run_20261201_mixed200_action_rules_pair_01/exports/no_rules_alarm31_01/online/index.html)。本地浏览器检查了全部 31 条开启/关闭红线与两个节点间实际帧跨度，并抽查 R017 的中英文、报警帧定位与 RGB。

生成先运行 media.py，再运行 build.py，使用既有 StreamVLN 环境，仅读取历史数据。未运行导航或模型推理。

公网发布于 2026-12-01T08:23:33.882246+00:00。[在线回放](http://134.175.18.101/vln/rxr200_no_rules_alarm31_20261201_02/index.html) · [发布回执](../../../../../../outputs/visualization_publishing/publish_20261201_082323_498608/publication.json)。发布服务器空间有限，实际在线源为 online_compact/index.html，RGB 预览每帧 320×240 WebP，离线为 640×480。705 个发布文件已做远端 SHA-256 校验，入口 HTTP 200。入口哈希 `211059bee77515c84bf2312a2c2bc8fe5634a4839fef12c02bbfe17ed1e4f67b`。
