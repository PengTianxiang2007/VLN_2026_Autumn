# M13-lite · 任务内记忆与偏航识别图解

2026-12-17 UTC，基于 85b1f9e 工作区。[当前固定版](../run_20261217_spatial_04/README.md)的双语交互说明。目的在于区分三类任务内记忆、模型提问时机和两位专家的报警规则。架构图使用手绘示意，不依赖特定轨迹。案例只用 OpenNav-100 的现成前视录制、动作与问答，按 M13-lite 逐窗对齐。统计来自已保存的四批结果，导航 seed 100。不做新评分、模型推理或导航控制。

构建入口为本目录的 build.py，使用项目 qwen27b-vllm 环境。源码、译文和方法说明留在本目录，离线输出在 outputs/deviation_progress/rxr500/m13_lite_explainer/index.html。通过项目标准发布工具拆分并上传。不改动 v106 页面和冻结策略。

## 交付与核对

[打开双语页面](http://134.175.18.101/vln/evorecoverynav_m13_lite_memory_web_20261217_01/index.html) · [架构图](scene.svg) · [数据导出](build.py) · [交互逻辑](app.js) · [正文翻译](translations.json)

- 原始方法见[任务内记忆](../run_20261217_spatial_02/METHOD.md)和[评估报告](../run_20261217_spatial_02/REPORT.md)。案例为 OpenNav 的 StreamVLN 454、1051 和 ASENA 1133、559。另取 StreamVLN 191 第 45、46、118 帧展示一个地点的两次到访。室内示意图为手工矢量图。
- 在本目录执行 `python -B build.py` 读取已存档记录，导出 raw.json 并打包为 index.html。仅调整界面可用 `python -B build.py --assemble`。原始样本和模型问答保持不变。
- 浏览器核对了 41 个检查窗口、116 次问答用图、双语切换与轨迹定位、4 个分组 × 3 个专家视图、模拟触发和 320 至 1440 像素的 6 种宽度。拆分版也在本地核对了重访图和英文回放。
- 发布完成于 2026-12-17 12:21:01 UTC。在线入口 230,620 字节，公网 HEAD 返回 HTTP 200，远端入口与 273 张配图的 SHA256 验证通过。记录副本在离线页同目录的 publication.json。在线包和原始发布记录位于发布工作树的 outputs/visualization_publishing/evorecoverynav_m13_lite_memory_web_20261217_01/ 和 publish_20261217_122058_608048/。
- 离线 HTML 的 SHA256 为 `e1659479c827f7bdb1fd1b26e8005430e6a64c253aaef0dd20ae860118aecd2f`。
- 在线 HTML 的 SHA256 为 `310bba312bc81da8cd163cec2c6305fb3d8d42fbe34995bb0596ec4d2aae94fc`。
