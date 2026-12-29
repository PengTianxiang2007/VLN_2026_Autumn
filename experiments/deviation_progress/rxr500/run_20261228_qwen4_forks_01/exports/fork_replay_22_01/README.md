# Q4 · T 版 22 条有岔路存档的轨迹回放

[在线交互回放](http://134.175.18.101/vln/evorecoverynav_q4_forks_t22_20261228_01/index.html) · [发布记录](published.json) · [校验明细](verification.json)

导出于 2026-12-28 UTC。来源是[开发试验](../../README.md)的 dev6/T 和[逐条复核](../../dev6/T_readback.json)。从同一批 24 条离线轨迹中选出有存档的 22 条，共 59 条记录。每条轨迹同一观察帧只取最后版本，不按质量筛选。原始 OpenNav 录制 seed 100，监督 seed 2，每 10 个动作判定，拟停优先。Git 85b1f9e5bc3c761b07554b3c90387851a56120be 及当时未提交的更改。只用 CPU 做回放导出，未重跑推理或修改模型输入。

## 查看

- 默认打开 ASENA #1139 的第 14 帧。勾选“显示已存岔路口”显示当前轨迹全部记录，取消勾选可隐藏所有编号和引线。开关在切换轨迹和语言时保留。点击编号回到观察帧，点击选路证据查看模型引用的后续画面。
- 引线锚点取原始录制里 at 帧的相机水平位置。两条出口描述没有各自的世界坐标。转向、重复记录或多个相近的观察点可能共享一个锚点。蓝色为当前选中项，绿色为通过复核，其余为灰色。地图和轨迹用实测位姿、四元数朝向和 Habitat 可通行网格绘制，网格分辨率为 2.5 厘米。两条跨层轨迹支持自动跟随楼层和手动切换。
- 复核依据为当时的画面和动作。59 条记录中 20 条通过，分布在 16 条轨迹上。39 条记录在后续请求中原样出现，共 58 次，其中 14 条记录通过。上方统计按记录数汇总。出口文字和选路保留原答，单独展示复核结论。可用中文和 English 切换语言，原始 JSON 始终保留英文。
- 原版和 T 版均复用同一批录制，未接管。22 条导出轨迹两版均为 SR 17/22（77.27%），含失败平均 SPL 0.718280。完整 24 条开发轨迹两版均为 SR 18/24（75%），含失败平均 SPL 0.694415。
- 地图、参考路径、任务结果和复核说明仅用于事后展示。复核不代表环境可达性的真值。

## 生成和检查

从仓库根目录运行。导出目录在 experiments 与 outputs 下保持相同相对路径。build.py 复用 2026-12-19 已有回放的 mapdata.py，对照逐帧动作、位姿、各监督窗口最终存档、后续请求及配对分数。原始 RGB 分辨率分别为 720 × 720 和 640 × 480，保留起点、转向、碰撞和停止帧。图片从 PNG 转为 WebP。移动端和桌面端均可使用。

~~~bash
V=experiments/deviation_progress/rxr500/run_20261228_qwen4_forks_01/exports/fork_replay_22_01
J=outputs/deviation_progress/rxr500/run_20261228_qwen4_forks_01/exports/fork_replay_22_01
source ../../../envs/activate-streamvln.sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B "$V/build.py"
export LD_LIBRARY_PATH=/tmp/rsi-binary/lib:$LD_LIBRARY_PATH FONTCONFIG_FILE=/tmp/v106ui/fonts.conf
node "$V/check.cjs" "$J" "$J"
~~~

执行 build.py --extract 只导出数据和媒体。已有数据时 --assemble 只重新组装 HTML。浏览器检查可通过 PLAYWRIGHT_DIR 和 CHROME_BIN 指定工具位置。按[发布手册](../../../../../../docs/VISUALIZATION_PUBLISHING.md)拆分图片后，运行 node "$V/check.cjs" "$在线目录" "$J/online_qa" 对拆分版复查。每次重新发布使用新版本号。

[逐条校验](verification.json)覆盖 22 条轨迹、1,224 帧、59 个标记、24 个选路证据、58 次回读和两种语言。原始轨迹点全部通过导航网格邻域检查。离线单文件和本地在线拆分版均通过 Chromium 交互检查，包括 390、768、1024、1280、1440 像素宽度。1,202 张去重图片全部校验 SHA256 并实际解码。两个版本均未将原始日志、文件路径和模型请求打包发布。

## 导出文件

- 离线单文件为上面的 J/index.html，SHA256 为 a21a1b253f59bbcccea5785026d8ea16483650cced2be14c970d671ec50de851。
- 在线拆分版位于 outputs/visualization_publishing/evorecoverynav_q4_forks_t22_20261228_01，入口 index.html 的 SHA256 为 f9126ec4c1a28d99849eb52d25850840e0ada619e71a5d8193659ac3d935861b。

2026-12-28 09:12:13 UTC 发布完成。用户确认服务器已重装并授权启用 IIS。通过 Windows OpenSSH 在账户私有目录暂存、解包、校验，随后移动到 IIS 的独立版本目录。发布脚本使用 --verify-only 重验全部 1,203 个文件的远端 SHA256，入口 HTTP HEAD 200，类型 text/html，长度 479,869 字节。另从公网读取入口和两张 WebP 图片，逐字节比对一致。完整记录保存在 outputs/visualization_publishing/publish_20261228_091209_651344/publication.json。

公网 Chromium 抽查了 ASENA #1139。第 14 帧默认显示 4 个编号，关闭后为 0 个，重新勾选并点击第 3 个编号跳到第 36 帧，原图已加载。全量交互检查在本地完成。
