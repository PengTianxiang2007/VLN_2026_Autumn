# RxR 30 条轨迹与 10 例偏航评审回放

已完成 10/10 例、52 次区间判断；5 例途中报警，3 例终点首次报警，2 例直到终点未报警。[在线回放](http://134.175.18.101/vln/rxr30_astra62_review10_map_20261127_01/index.html)。

沿用 sampler_v002_active_20261127_01 的原始轨迹、图像与候选，从每例 review/result.json 和 outcome.json 加载实际有效节点、逐轮双语回答、首次报警区间、报警可用帧和指定回退点。此次为离线判断，没有执行回退或恢复。当前与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

入口脚本为 scripts/export_rxr10_review.py，导出到 outputs/deviation_progress/rxr30_v006/run_20261127_04_astra62_10/exports/review_map_20261127_01。index.html SHA256 为 8ec3a0e7947104c4a204f642a1efb7726d175c99f11739de059635cecdbce69e，cases.js 为 cff2947f0e6aa69f6545f554b8bd690555d68be9e2a4c20c04f4ae1c6e7df17f。

本地浏览器核对 30 条任务、52 次判断、双语切换、回退点跳转与终止帧，首次上传因远端空间不足中断，复用上一版哈希相同的图片后，于 2026-11-27 14:36 UTC 完成远端逐文件 SHA256 与公网 HTTP 200 检查。成功记录见 outputs/visualization_publishing/publish_20261127_143640_209349/publication.json。
