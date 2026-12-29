# StreamVLN T2 · 36 条实际接管任务的同步回放

2026-12-19，基于 [T2 独立全量评测](../../README.md) 导出，无新导航推理或额外计分。以 seed 100 的 paired.csv 内 interventions > 0 选取 36 条唯一 ID，其中 27 条仅原地改写、9 条有物理动作，排除全程放行及未报警任务。保留同 ID 同 seed 原版 R2 作为对照。T2 使用 GPU 1 在线监督的既有记录，不重启服务。导出只使用 CPU。

当前仓库 85b1f9e 及未提交的工作区代码。V 为本目录，J 为当前全量轮 outputs 下对应的 exports/recovery_replay_01。原始 RGB 与动作来自原版 round2 和本次全量已评分轨迹。绝对位姿不在运行时信息中，故仅在事后分析按实际指令回放 Habitat 的运动控制器与原导航网格。以已执行动作序号为时钟。交还、接管不单独添加虚构帧。对照校验原轨迹成败与 SPL，遇到不一致先查明原因。保留真实观测和原始英文，另配中文展示。使用离线资源包与按需加载的在线站点，均只发布回放所需字段。

[在线交互回放](http://134.175.18.101/vln/evorecoverynav_streamvln_t2_replay36_20261219_01/index.html) · [离线包](http://134.175.18.101/vln/evorecoverynav_streamvln_t2_replay36_20261219_01/StreamVLN_T2_Recovery_36.zip) · [发布记录](published.json)

离线包需完整解压后打开 index.html，保持 frames 目录与脚本的相对路径不变。鼠标拖动进度条，方向键单步，空格播放或暂停，点击地图编号或接管记录定位。可按结果与接管类型筛选，顶部切换 T2 和原版 R2。

## 数据与回放

- 36 条 T2 中 16 条救回，1 条误伤，2 条保持成功，17 条仍失败。实际接管 81 次，其中 72 次原地改写，9 次物理纠偏后改写。共 163 个外部物理动作，包含转向。仅放行的 15 条和未触发的 49 条不收录。混合任务中保留完整实际轨迹，放行不生成单独的接管卡。
- 默认展示 #308 第二次接管 F120。点击编号跳到接管，点击交还查看交还时刻。物理动作发生在接管帧后的第一步至交还帧，原地改写的两者同帧。面板以当次交还记录为单位，显示已采用的指令、当时记录的理由、被丢弃队列和专家预览。预览可能与后续实际执行不同。原版与 T2 可分别拖动，首次接管前动作和 RGB 已核对，分开后无时间对齐假设。
- T2 与原版分别为 5,952 和 3,533 个观测时刻，含第 0 帧和终帧。RGB 为记录的 640 × 480 PNG 转码成的 WebP。相同画面在任务内复用，6,570 张唯一图片组成 563 个按需读取的文件。保留转向、遇阻、停止等所有时刻。36 条原始指令、81 条改写、81 条记录理由用同一键关联双语，英文保持原记录。
- 地图使用原始场景的导航网格，按 2.5 cm 采样，沿楼梯分层显示。连续原地转向只改变箭头朝向。离线重建包含滑动碰撞处理，轨迹点与导航网格邻域检查全部通过。两版共 72 条轨迹终局成功标记与 SPL 全部吻合，最大 SPL 绝对差为 0，详见 [逐条校验](verification.json)。轨迹取自控制器重放，未采集真值位姿。距离为离线可通行路径距离。目标、参考路径和原版分支均未供线上决策使用。
- 地图的编号为实际接管次序，橙色段和空心橙点表示物理纠偏和交还。评审来自 M192 有效评审列表，报警为监控器的判断。图层可分别显示报警窗口、报警至下一次同段评审、实际评审时刻及空间记忆位置。M192 未记录脚本传送或固定回退节点，不臆造此类标记。

## 生成与本地浏览器复查

在项目根目录运行。历史导出已固定，再次导出时使用新编号。源码为本目录文件及同仓库 run_20261218_m192_01/memory_web/encode.c。浏览器使用本机已有的 Playwright 和 Chromium。

```bash
V=experiments/agent_recovery/evo_recovery_v001/run_20261219_stream_three_full_01/exports/recovery_replay_01
J=outputs/agent_recovery/evo_recovery_v001/run_20261219_stream_three_full_01/exports/recovery_replay_01
source ../../../envs/activate-streamvln.sh
mkdir -p "$J"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B "$V/track.py"
python -B "$V/mapdata.py"
python -B "$V/media.py"
python3 -B "$V/build.py" --zip
LD_LIBRARY_PATH=/tmp/rsi-binary/lib:${LD_LIBRARY_PATH:-} FONTCONFIG_FILE=/tmp/v106ui/fonts.conf node "$V/check.cjs" "$J" --all
```

## 发布核验

- 发布时间为 2026-12-19T10:35:40.598844+00:00。本地源文件为 J/site/index.html、style.css、map.js、app.js、data.js、frames/ 下的观测分块及 StreamVLN_T2_Recovery_36.zip。正式发布脚本使用已有发布工作树 vln-rxr-online-e3c1c5b 的 scripts/publish_visualization.py，参数为 --html 指定入口、--name 指定独立版本及逐项 --asset 声明 site 内的其余 568 个文件。无其他文件上传。完整清单位于 J/publication.json。
- 569 个发布文件本地与远端 SHA256 已核对。公网索引、ZIP、抽查的帧包、脚本和样式均为 HTTP 200，长度与本地一致。ZIP 完整性校验通过。已在本地 Chromium 验证桌面和手机宽度、鼠标拖动、播放、跳转、双语、原版切换、36 条任务共 81 次接管的 270 处帧检查。检查记录与截图见 J/check.log、J/desktop.png 和 J/phone.png。
- index.html SHA256 为 `3396812b27b1c26ed2531a379071a08a8c066cde3343731dab7793d5cf1c3c8a`。离线包 SHA256 为 `6c9a7d2eb188006a8a37104efc517305897c302c6fc0493cd9940367da0f56da`。
