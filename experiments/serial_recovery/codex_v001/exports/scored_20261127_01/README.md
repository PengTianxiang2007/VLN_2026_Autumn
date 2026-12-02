# Codex 全程恢复：已评分 60 条配对可视化

- 固定时点：2026-11-27 08:09:59 UTC；总计划 73 条中的 60 条唯一正式评分任务，seed 2。0036 为 25 条，0208 为 12 条，0240 为 23 条。其余 13 条未评分，不计入成绩；旧技术中断后接续的尝试不重复计数。
- 来源为 run_20261126_11_scene0036_terminal_rgbfix、run_20261126_12_scene0208_0240_after_terminalfix 和 run_20261127_02_resume30，逐条目录见 [snapshot.json](snapshot.json)。不重新运行评测，不停止仿真或模型。
- 当前 SR 40/60（66.67%），平均 SPL 0.4781040119764124；同 episode / seed 2 原版 SR 32/60（53.33%），平均 SPL 0.4256480911188975。失败转成功 14，成功转失败 6，26 条实际由 GPT 接管。SPL 含全部失败任务。
- 沿用 core/serial_paired_snapshot.html 与 .js 的配对模板、地图投影和双 RGB 进度条。新适配入口为 scripts/export_serial_codex_replay.py，页面模板为 core/serial_codex_replay.html / .js。
- 俯视地图支持鼠标拖动、以光标为中心的滚轮缩放、复位按钮和双击复位。逐帧播放、图层及语言切换保留视区；切换任务重置视区。
- 当前轨迹、原版轨迹、参考路线、有效节点、实际接管选用的回退目标、偏航节点到同段下一节点/接管起点、实际 GPT 恢复及续走轨迹、被判偏航的区间均可独立勾选。实际恢复是逐步运动，无物理跳转；原版没有节点评审，不能将当前节点套到原版上。
- 有效节点读取实际 review_nodes / effective_nodes；物理终止时未写 review/result.json 的 12 条，读取 review/state.json 的最终 active_ids 与对应已发布候选。删除的候选不作节点标记。包含 163 个有效/评审终止节点。
- 当前 6,499 张、原版 5,543 张 RGB。当前帧按原观测与工具调用实际时间排序，保留观察调用及末帧；F 为原生帧号，R 为恢复移动数，# 为工具调用序号。原版视频裁剪原生 640×480 RGB 区域；在线图集按旧模板缩至 480×360、JPEG quality 81，完整原 PNG/MP4 保留在源目录。
- 默认中文，完整保留中英文任务指令、偏航评审正文、107 条恢复发言及实际恢复 prompt；翻译不改实验输入、模型结论或评分。节点资格原始候选审阅未在本页额外展开，页面展示最终有效节点及完整偏航评审/恢复记录。
- 每条展示原版/当前是否成功、SR、SPL、NE、TL、终止原因、原版与当前耗时、评审等待和恢复耗时。模型声明完成与正式成功分开。计时不含模型/场景加载，不累加旧失败尝试；运行服务器和日期不同，不能据此作严格同机速度比较。

## 导出与验证

```bash
PYTHONPATH=/tmp/vln-export-py-20261127 .runtime/crossing_vllm27/bin/python -B scripts/export_serial_codex_replay.py outputs/serial_recovery/codex_v001/exports/scored_20261127_01/snapshot.json experiments/serial_recovery/codex_v001/exports/scored_20261127_01
```

fonttools 4.69.1 仅安装到 /tmp；复用现有 OpenCV/Pillow 环境。源码提交与未提交导出差异哈希见 [source_manifest.json](source_manifest.json)。逐条成绩见 [paired_results.csv](paired_results.csv)。

一次针对性本地 Chromium 检查已通过：60 个任务选项、拖动、滚轮缩放、复位、拖动后切帧保持视区、中英文切换保持任务/帧/回答、纠错图层开关、有效节点计数以及零页面异常。浏览器使用纯 CPU，未启动导航或模型推理。验证摘要见 [validation.json](validation.json)。

本地网页与离线 ZIP：outputs/serial_recovery/codex_v001/exports/scored_20261127_01/。发布结果将在标准上传、远端哈希与 HTTP 200 验证后补记。

## 已发布

- 在线回放：http://134.175.18.101/vln/codex_serial_goal180_paired60_web_20261127_01/index.html
- 离线包：http://134.175.18.101/vln/codex_serial_goal180_paired60_web_20261127_01/replay_offline.zip
- 入口 SHA256：`6525e00b143255bbd997d99b62155066f76c9b675c785faea28cc8b497921bd4`。标准发布 phase=published，全部静态资源远端哈希校验及公网 HTML HTTP 200 快速检查通过。发布明细：`outputs/visualization_publishing/publish_20261127_082447_138906/publication.json`。保留旧网页版本。
