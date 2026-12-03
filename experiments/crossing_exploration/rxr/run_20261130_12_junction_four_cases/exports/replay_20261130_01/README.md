# RxR 四条失败轨迹的回退点识别回放

[在线打开](http://134.175.18.101/vln/rxr_zsNo4HB9uLZ_junction_matches_replay_20261130_01/index.html) · [离线单文件](../../../../../../outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/exports/replay_20261130_01/index.html)

回放使用已完成的逐帧匹配，覆盖 C04（100 帧）、C14（109 帧）、C22（96 帧）、C24（118 帧），共 423 帧。俯视底图和 8 个节点的代表站位取自[本轮图集](../../../run_20261130_09_junction/exports/atlas_20261130_02/README.md)。实线连接已走过的原始观测位置，当前位置和朝向由帧位姿给出。虚线连接当前 episode 的 `reference_locations`，四例分别有 52、81、46、54 个参考位置。节点与编号、参考轨迹均默认显示，两个复选框独立控制显隐。

拖动进度条可逐帧查看前视观测、Base 和 Large 命中的节点、对应的参考图与余弦相似度。“全部 8 个节点的分数”在两个模型下分别按分数降序排列，使用已保存的完整精度排序后显示四位小数。两版均以视觉最相似的节点作为预测。

[生成器](build.py)从原始前视 PNG、真实位姿、参考路线和已保存的匹配 CSV 生成[网页模板](replay.html)的数据。显示用图像编码为 640×480 WebP。基线提交为 `ba9159f19ec19f688b71a63503e47a98e377c550`。在仓库已有 Pillow 的 Python 环境中运行本目录的 `build.py` 即可生成离线文件。

2026-11-30 12:31:56 UTC 发布。离线 HTML SHA256 为 `47f82b86eaa0c4c4c9625f95342d582eb7839eaf1b66025e63b703012a660aff`，在线 HTML SHA256 为 `05517d25ec561a10ec246390229350b3babef345ab9ffd104f5c6bff697654b9`。本地浏览器抽查每条轨迹的首帧、中间帧和末帧，验证地图进度、实际图片、命中节点、两组降序分数、图层独立切换、双语显示和手机布局。公网入口 HTTP 200，入口及 451 个静态资源的远端 SHA256 全部通过。[浏览器记录](../../../../../../outputs/crossing_exploration/rxr/run_20261130_12_junction_four_cases/exports/replay_20261130_01/browser_check.json) · [在线清单](../../../../../../outputs/visualization_publishing/rxr_zsNo4HB9uLZ_junction_matches_replay_20261130_01/online_manifest.json) · [发布回执](../../../../../../outputs/visualization_publishing/publish_20261130_123150_790406/publication.json)。
