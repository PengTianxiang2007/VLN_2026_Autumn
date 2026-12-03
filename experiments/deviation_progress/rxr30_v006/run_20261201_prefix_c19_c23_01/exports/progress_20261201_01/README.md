# RxR30 回退点回放 · 当前位置的语义进度

沿用 30 条轨迹的回退点回放。标题右侧显示选中案例的完整任务指令，默认中文，切换 English 查看原文。地图上方按当前位置显示最近到达的评审节点及模型给出的累计进度；如果六帧窗口稍后结束，同时标注结果可用的帧号。两次节点之间沿用最近节点，终止位置使用实际终止评审。C19、C23 共 12 条真实输出，其余 28 条标记为未评审。

[在线回放 · C19](http://134.175.18.101/vln/rxr30_checkpoint_semantic_progress_20261201_01/index.html?case=C19&frame=11) · [C23 终止位置](http://134.175.18.101/vln/rxr30_checkpoint_semantic_progress_20261201_01/index.html?case=C23&frame=55) · [单文件离线 HTML](../../../../../../outputs/deviation_progress/rxr30_v006/run_20261201_prefix_c19_c23_01/exports/progress_20261201_01/index.html) · [导出脚本](build.py)。

导出命令为 `python3 -B experiments/deviation_progress/rxr30_v006/run_20261201_prefix_c19_c23_01/exports/progress_20261201_01/build.py`。浏览器已逐条核对 12 次评审的英文模型原文与中文指令前缀、帧号、双进度条、终止节点及移动端布局。在线页面复用原回放已发布的 517 个地图与图片文件，哈希已复核。[素材核验回执](../../../../../../outputs/visualization_publishing/publish_20261201_030903_542160/publication.json)。

2026-12-01T03:10:02.568930+00:00 发布完成，公网入口 HTTP 200，在线 HTML SHA-256 为 `88b3ee8fad49ef481a3f97a858a29a2a1a3b61bf5029734c7ed8e385fde3bfd4`，离线 HTML SHA-256 为 `72f4d0606ec75e73fa1759c3c31d3fd488fd25c0057b4d27bf403e38077f5653`。[发布回执](../../../../../../outputs/visualization_publishing/publish_20261201_031001_044342/publication.json)。
