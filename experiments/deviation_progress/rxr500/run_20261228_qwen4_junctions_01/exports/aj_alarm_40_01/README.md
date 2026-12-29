# AJ · fork精简版 · 40 条偏航报警轨迹

[40 条回放](http://134.175.18.101/vln/evorecoverynav_q4_aj_alarm40_20261228_01/index.html) · [从无记录的第 31 条开始](http://134.175.18.101/vln/evorecoverynav_q4_aj_alarm40_20261228_01/index.html#31) · [发布记录](published.json)

2026-12-28 UTC 开始。按用户指定从 153 条导航失败且报过警的轨迹中，不放回分层抽取 30 条全程有分叉记录和 10 条全程没有记录的轨迹。各层按轨迹标识排序再使用随机种子 20261228 抽取。原始导航 seed 100，Q4 固定十步监督 seed 2，不重跑模型。保留首次报警时序、地图与实测轨迹、观察帧和首次写入时刻，中文和英文对照。仓库基于 85b1f9e5bc3c761b07554b3c90387851a56120be 及工作区已有修改。

## 样本与查看方式

从 [AJ 首次报警明细](../../final/at_alarm_AJ.csv) 的 153 条失败且报警的轨迹中抽取。01–30 来自全程有记录的 130 条，31–40 来自全程无记录的 23 条。固定比例抽样只用于回看。分组排序与抽样见 [select_cases.py](select_cases.py)，样本、首次报警和结果哈希见 [selection.json](selection.json)。AJ 和原版复用录制，所选 40 条 SR 均为 0/40（0%），含失败的平均 SPL 均为 0。

打开轨迹默认定位到首次报警。27 条在行进中首次报警，13 条在拟停复核中首次报警。按观察帧首次写入的窗口统计，27 条在首次报警之前已有记录，03 在报警当轮首次写入，12 和 20 直到后来才写入。其余 10 条全程没有写入。右侧三栏分别显示报警前、当轮和以后的新增记录数。

- 点击编号跳到 AJ 写入的观察帧，点击对应的写入帧可看该轮结束时的画面。AJ 只存 at，不回读。全程按不同观察帧计数。同一位置可能有多帧，未进行人工筛选或地点合并。
- 地图显示真实录制中的相机位置和朝向，勾选开关可显隐全部编号及引线。目标和参考路线只供事后查看。RxR 的 StreamVLN 录制通过同任务 ASENA 文件补齐参考路线，核验场景、任务编号、指令和目标一致。位姿与动作取自当前专家。所有轨迹点通过地图邻域检查。
- 监督轮次滑块可逐轮查阅输入帧。拟停复核分别展示全程抽帧和实际存在的补充观察。38 条有首次报警原文，27 和 30 只给出 C 判定，页面单独提示。指令与首次报警说明均可中英文切换。
- [校验记录](verification.json) 涵盖 5,864 帧、594 轮检查、153 个帧号标记。离线单文件和拆分版均在本地 Chromium 逐条检查，覆盖全部标记跳转、观察与写入帧、双语、播放、地图显隐、分组筛选和手机布局。另在本地 HTTP 下检查 01、03、12、20、31 直达链接，切换轨迹和语言后地图开关状态保持不变。

## 复现导出

在仓库根目录执行。build.py 复用 recovery_replay_01 的地图导出代码。media.py 将原分辨率图像转为质量 84 的 WebP，按原始图像哈希去重。输出在 outputs 下与源码平行的目录。

~~~bash
V=experiments/deviation_progress/rxr500/run_20261228_qwen4_junctions_01/exports/aj_alarm_40_01
J=outputs/deviation_progress/rxr500/run_20261228_qwen4_junctions_01/exports/aj_alarm_40_01
python3 -B "$V/select_cases.py"
../../../envs/asenavln/bin/python -Bu "$V/media.py"
../../../envs/asenavln/bin/python -Bu "$V/build.py" --extract
python3 -B "$V/build.py" --assemble
export LD_LIBRARY_PATH=/tmp/rsi-binary/lib:$LD_LIBRARY_PATH FONTCONFIG_FILE=/tmp/v106ui/fonts.conf
node "$V/check.cjs" "$J" "$J" --screens
~~~

网页按[仓库发布流程](../../../../../../docs/VISUALIZATION_PUBLISHING.md)拆分媒体并发布。浏览器路径可通过 CHROME_BIN 和 PLAYWRIGHT_DIR 指定。后续复核可逐条查看 31–40 是否有未记下的可选方向，对照 01–30 查看已记帧能否支持真实选路。

## 发布与校验

- 离线文件为 outputs/deviation_progress/rxr500/run_20261228_qwen4_junctions_01/exports/aj_alarm_40_01/index.html，SHA256 为 c06387f961c92a58178c9f5e6b8ea1bc5292cd936723777b72a706f31f7a102e。
- 在线入口为 outputs/visualization_publishing/evorecoverynav_q4_aj_alarm40_20261228_01/index.html，SHA256 为 fbd9bf95f404cfd9a422f84b7fb22ddb8517c1003575aacd9651d96c93a16757。清单为同目录下的 online_manifest.json。
- 2026-12-28 14:09:00 UTC 发布到指定的 Windows Server 独立目录。共 4,507 个文件，包含 4,506 张按需读取的 WebP。全部远端 SHA256 通过。公网入口 HEAD 200，类型 text/html，长度 1,505,241 字节。完整记录为 outputs/visualization_publishing/publish_20261228_140725_716460/publication.json。浏览器交互检查在本地完成。
- 首次发布前当前工作区缺少认证文件，在创建远端目录前失败。核对同一服务器后，通过原发布工作树已有的私有认证文件完成发布，临时链接已移除。未更改服务器设置。
