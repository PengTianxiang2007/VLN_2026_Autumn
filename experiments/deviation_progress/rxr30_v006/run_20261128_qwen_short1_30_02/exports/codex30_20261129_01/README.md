# RxR 30 条 Qwen27B 与 Codex 偏航识别回放

[在线回放](http://134.175.18.101/vln/rxr_qwen_codex30_20261129_01/index.html) · [离线 ZIP](../../../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_short1_30_02/exports/codex30_20261129_01/rxr_qwen_codex30_offline.zip) · [导出脚本](export.py) · [发布回执](../../../../../../outputs/visualization_publishing/publish_20261129_131655_029023/publication.json)

复用[双 Qwen 页面](../paired30_20261129_01/README.md)的 30 条轨迹、逐轮原始判断、地图和前视图。第三项读取 [Codex 完整方法组清单](../../../../../../outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json)，其中 10 例按清单复用[早期评审](../../../run_20261127_04_astra62_10/README.md)，另外 20 例取同轮 full/detection。模型为 GPT-6.2 Astra medium。按 episode、案例编号、原始指令匹配，30/30 均有 Codex 判断，168 轮，26 例报警，4 例全程未报警。两种 Qwen 采样分别有 14 和 19 例报警。均为原版错选样本。

Codex 节点标记使用 review_nodes，包含实际登记的终止节点。偏航正文保留历史各轮对话返回的双语区间描述、理由、指令与视觉证据、累计进度和未决事项。评审输入可跳到会话已有帧或本轮补图。回退目标与首次报警可用帧读取 outcome.json。页面中的回退点为评审建议。本次仅导出离线判断，两组导航 SR 和平均 SPL 均为暂无，已评分 0 条。

本地 Chromium 核对 30 例、168 轮、中文与英文、同帧方案切换、回退与证据帧跳转、地图与前视图。发布于 2026-11-29T13:16:57.279453+00:00，入口 SHA256 为 c9c8adc70f89fc5a395502358c7670f78e854733f4f32957a2066844cf368fdb。5 个发布文件远端 SHA256 与公网入口 HTTP 200 通过。全批离线 ZIP 可在网页中生成。
