# 121 张路口图库的四条失败轨迹回放

[打开在线回放](http://134.175.18.101/vln/rxr_zsNo4HB9uLZ_dense_matches_replay_20261130_01/index.html) · [离线单文件](../../../../../../outputs/crossing_exploration/rxr/run_20261130_15_dense_four_cases/exports/replay_20261130_01/index.html)。

2026-11-30 14:21:36 UTC 发布。公网入口 HTTP 200，入口及 497 个资源通过远端 SHA256 校验。离线入口 SHA256 为 `91172c5cb2248224f0dc007bd363e59d81e226db936c81a4d863fd3efb9551a2`，在线入口 SHA256 为 `88d3489ce43bf4b227452514cb0f2fa4ca9f11cd6557de7dfca427aba568f99a`。

本地浏览器已核对四条轨迹的首、中、末帧，验证进度条、节点和参考轨迹的独立开关、分数排名、双语切换及手机布局。[浏览器检查](../../../../../../outputs/crossing_exploration/rxr/run_20261130_15_dense_four_cases/exports/replay_20261130_01/browser_check.json) · [在线拆分清单](../../../../../../outputs/visualization_publishing/rxr_zsNo4HB9uLZ_dense_matches_replay_20261130_01/online_manifest.json) · [发布回执](../../../../../../outputs/visualization_publishing/publish_20261130_142130_896228/publication.json)。

使用已冻结的 423 帧匹配结果导出 C04、C14、C22、C24。地图底图和 P01 至 P08 的双语地名沿用同场景的 33 张版。节点标记的位置取本轮实拍站位中，到该节点其他站位水平距离总和最小的一处。Base 与 Large 各自的命中照片取自本轮 121 张图库。分数取自本轮的 `matches.csv` 和 `node_scores.csv`，导航位姿和参考路线取自对应 episode。页面默认中文。

沿用[四轨迹回放模板](../../../run_20261130_12_junction_four_cases/exports/replay_20261130_01/replay.html)。在仓库根目录复现导出：

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -B experiments/crossing_exploration/rxr/run_20261130_12_junction_four_cases/exports/replay_20261130_01/build.py --matches outputs/crossing_exploration/rxr/run_20261130_15_dense_four_cases --reference-catalog outputs/crossing_exploration/rxr/run_20261130_14_dense_junction/catalog/index.json --destination outputs/crossing_exploration/rxr/run_20261130_15_dense_four_cases/exports/replay_20261130_01
```
