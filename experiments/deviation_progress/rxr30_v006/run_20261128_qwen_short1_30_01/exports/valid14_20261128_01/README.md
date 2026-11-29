# Qwen27B 三选一去重 · 14 条有效轨迹回放

[在线回放](http://134.175.18.101/vln/rxr_qwen27b_short1_valid14_20261128_01/index.html) · [下载离线回放包](http://134.175.18.101/vln/rxr_qwen27b_short1_valid14_20261128_01/qwen27b_rxr_valid14_offline.zip)。2026-11-28 18:13:36 UTC 发布，226 个文件已通过远端 SHA256 校验，公网入口 HTTP 200。[发布回执](../../../../../../outputs/visualization_publishing/publish_20261128_181259_716409/publication.json)

从 30 条串行离线评审的 `run_20261128_qwen_short1_30_01/results.json` 中选择全部 `valid=true` 的 episode。每条使用该记录指向的有效尝试。8 条报警，6 条审完最后一个有效节点未报警，另外 16 条技术异常不在导出中。本批采用三选一去重与 Qwen精简版1 偏航判断。

回放含原始指令、参考路线、录制轨迹、前视图、实际评审的有效节点、去重结果、评审区间和逐次判定。发生偏航时可分别跳到指定回退目标、判定区间终点和报警可用帧；离线评审未执行物理回退。两种语言对应同一 episode、评审和帧；[英文进度译文](progress_en.json)按中文原答指纹关联。前视素材和双语指令取自冻结的 RxR 30 例回放。

使用 [build.py](build.py) 和 [review.js](review.js) 生成与既有 RxR C11 模板一致的俯视地图、全程 RGB、双滑条及图层。本地输出共 14 条轨迹、1,822 帧和 83 次评审。Chromium 已检查 14 个案例、8/6 分组、两种语言、`uncertain` 与累计进度、未报警案例的末节点跳转、证据帧按钮和双滑条同步，未出现 JavaScript 异常。

[本地页面](../../../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_01/exports/valid14_20261128_01/index.html) · [离线 ZIP](../../../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_01/exports/valid14_20261128_01/qwen27b_rxr_valid14_offline.zip)。解压后打开 `index.html`。SHA256 分别为 `70f0b0e46607a2a63dbc1291937fecd5698c1799b9e4d9c96fb4aafb7b72d5a0` 和 `2d5176ecec35cb2676bbd7e5d19e398b9717aa153080505398dbcf6e0f776bed`。
