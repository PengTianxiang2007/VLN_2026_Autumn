# M13-diff · 无光流默认版
2026-12-17。从历史 M13-lite 保留灰度差分静止检查，删除光流。沿用已有判定与模型请求。复用四批历史数据核对逐窗结果和记忆。F 已公开，全部是回顾结果。旧配置与校验保持不变。

[下载 AI 阅读版 Markdown](http://134.175.18.101/vln/evorecoverynav_m13_diff_markdown_20261217_01/index.html#download) · [四批对照](../run_20261217_flow_01/summary.csv)

统一入口 scripts/run_memory_supervision.py 默认 M13-diff。使用 --version M13-lite 可复现旧光流版。保留旧版文件和冻结锁。新版 diff_runner.py 通过独立的 DifferenceBank 接入直接帧差，不修改全局 motion 函数。观察变化仅为运动估计。F 新增检出的 1665 可能由微小位移引起，不能解释为准确发现了一次折返。

在项目环境将 PYTHONPATH 指向本目录及相邻 run_20261217_spatial_04 和 m13_lite_explainer。ABL_OUT 指向同批 run_20261217_flow_01 输出。verify_diff.py 禁用 LK 并校验 1100 条逐窗结果、地点数量、前移帧、重访对，四批 14870 窗对齐。check_default.py 使用真实录制与缓存回答验证默认入口，StreamVLN 781 首报 66，ASENA 469 首报 60。cases.py 在 DST 下生成逐窗案例，再用 OUTDOC 指向 DST、M13_WEB_DIR 指向 m13_lite_explainer 执行 markdown.py。产物存放在 outputs/deviation_progress/rxr500/run_20261217_diff_01。

发布于 2026-12-17T13:21:07.384101+00:00。入口 HEAD 200，远端 SHA256 已验证，浏览器本地下载与源文件一致。记录见输出目录 publication.json。

- EvoRecoveryNav_M13-diff.md c64be3a4169f5583e6881d5520564946b6e7b62f900b3aa026927e862093ab63
- index.html 1d6ca7caeaeeb611e536eb29ad2acce34eebc7610f7b535233e12c9a5d5181d5
- Markdown.zip 93fbfccafeab36844003ed11101b256ab7cb61ef3591ac8434057d099ddc78f9
