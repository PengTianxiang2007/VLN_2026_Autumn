# 原版 9 节点图库的四条轨迹回放

[在线打开原版图库回放](http://134.175.18.101/vln/rxr_zsNo4HB9uLZ_original_matches_replay_20261130_01/index.html) · [离线单文件](../../../../../../outputs/crossing_exploration/rxr/run_20261130_13_original_four_cases/exports/replay_20261130_01/index.html) · [新版图库同帧回放](http://134.175.18.101/vln/rxr_zsNo4HB9uLZ_junction_matches_replay_20261130_01/index.html)。

2026-11-30 12:46:25 UTC 发布。离线 HTML SHA256 为 `885ba7f4b4c589e807aa92fae12c191797e6ea5953ed23e0c64ac4fe06320859`，在线 HTML SHA256 为 `c453912f161f24306999c3b8a69250d5642ae6a93d62f2c0547838e2617c048a`。本地浏览器核对四例首、中、末帧，验证 9 个节点标记、轨迹进度、参考路径显隐、逐帧匹配及分数排名、双语与手机布局。公网入口 HTTP 200，HTML 与 532 个资源通过远端哈希校验。[本地检查](../../../../../../outputs/crossing_exploration/rxr/run_20261130_13_original_four_cases/exports/replay_20261130_01/browser_check.json) · [在线拆分清单](../../../../../../outputs/visualization_publishing/rxr_zsNo4HB9uLZ_original_matches_replay_20261130_01/online_manifest.json) · [发布记录](../../../../../../outputs/visualization_publishing/publish_20261130_124618_938090/publication.json)。

复用[新版匹配回放的生成器和模板](../../../run_20261130_12_junction_four_cases/exports/replay_20261130_01/build.py)。传入本轮重新识别的结果目录与[原版俯视图集](../../../run_20261130_05_xhigh/exports/atlas_20261130_01/README.md)。节点坐标来自原版中心全景站位，逐帧前视图和机器人位姿来自原始导航记录，参考轨迹使用每个 episode 的 `reference_locations`。节点图层和参考轨迹均可独立勾选，拖动进度条联动显示 Base 和 Large 的参考照片、节点与分数，展开后给出全部 9 个节点按模型独立降序排列的分数。查询图、轨迹和帧号与 33 张图库的回放一一对应，两次探索各自编号。

```bash
python -B experiments/crossing_exploration/rxr/run_20261130_12_junction_four_cases/exports/replay_20261130_01/build.py \
  --matches outputs/crossing_exploration/rxr/run_20261130_13_original_four_cases \
  --atlas outputs/crossing_exploration/rxr/run_20261130_05_xhigh/exports/atlas_20261130_01/index.html \
  --destination outputs/crossing_exploration/rxr/run_20261130_13_original_four_cases/exports/replay_20261130_01
```
