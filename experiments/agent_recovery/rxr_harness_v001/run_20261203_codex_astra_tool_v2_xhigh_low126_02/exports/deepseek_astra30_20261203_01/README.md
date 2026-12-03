# DeepSeek 和两档 Astra 的 30 例报警恢复回放

[打开已发布的三版回放](http://134.175.18.101/vln/rxr_recovery_deepseek_astra30_tool_v2_20261203_01/index.html)。2026-12-03 13:02:21 北京时间完成发布，入口 SHA256 为 `fc7604c045947e4be443ad5428f9f9fe7f6d35097836e038ea4c0324758a6f98`。全部 1198 个文件已完成远端哈希校验，公网入口 HTTP 200。浏览器本地检查覆盖首末案例、三版 RGB、报警帧跳转、终点对齐、地图图层和中英文指令及最终报告。[发布记录](../../../../../../outputs/visualization_publishing/publish_20261203_050151_304160/publication.json)。

在相同的 30 个 episode 上，原版 SR 10/30（33.33%）、平均 SPL 0.2694，DeepSeek SR 10/30（33.33%）、平均 SPL 0.2193，Astra xhigh SR 28/30（93.33%）、平均 SPL 0.5381，Astra low SR 26/30（86.67%）、平均 SPL 0.5578。离线包为输出目录的 `rxr_recovery_30_offline.zip`，解压后打开 `index.html`。

从有正式评分且同 seed 可配对的 103 个 episode 中，按 case ID 排序，以 Python `random.Random(20261203).sample(..., 30)` 无放回抽样。[冻结样本](sample.json)。原版和三个恢复版本共用 Habitat seed 100；三版从同一报警返回帧和位姿接管，恢复预算为 300 个移动动作。导出读取每版正式评分对应的实际尝试，包括发生过技术重试的案例。

使用已有 RxR 回放的 Habitat 导航网格切片、真实位姿和分块 RGB 图集方法，四条轨迹可独立切换。三路恢复并排展示原生观测及动作；同步进度条在接管前按原版帧、接管后按累计移动及转向步数对齐。每个版本保留独立工具回执滑块，可查看不消耗移动预算的观察和最终 STOP。地图使用接管楼层的水平投影，显示实际有效节点、偏航节点至同段下一有效节点的轨迹及三版实走纠错路径。本轮没有物理回退跳转。任务指令和三版最终文字报告默认显示中文，切换 English 可查看原始日志文本。

本地素材位于同名 `outputs` 下的 `online/` 目录，入口为 `online/index.html`。从仓库根目录依次运行 `export.py prepare`、StreamVLN 环境下的 `export.py media`、`export.py translate` 和 `export.py build`。翻译通过已有的项目本地 Qwen 服务生成，仅用于回放。[样本成绩与入口哈希](summary.json)。

