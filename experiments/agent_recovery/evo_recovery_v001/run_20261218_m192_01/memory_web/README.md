# M192 记忆回放

2026-12-18。用已冻结的纯监督 OpenNav-100 录制核对时间、空间、进度记忆及报警。只选与本轮 development.txt 相交的 20 个不同 ID，每个专家 10 个。选入多岔口案例和有争议的成功报警、失败漏报，包含无岔口的对照。选择便于比较俯视图的单层路线。单例用于读图和人工核对。整组指标另从历史 200 条重计。

- 数据来自 run_20261217_memory_04 的 M192_confirm / confirm_M192_scored.csv 和对应捕获。只展示实际记录，绝不修改监督、导航或评测输入。历史实验名中的 confirm 与本轮恢复的 confirm.txt 是两次不同划分。
- 文件集中于本目录。构建结果在对应 outputs 目录的 memory_web 下，地图由原场景 navmesh 和逐帧坐标生成。图像只做浏览器媒体编码。末次 STOP 重复观察不额外画一步。
- 固定中英文界面和案例译文，原文以英文为准。按监督写入时间展开三类记忆，图标依事件证据定位。当前帧、历史监督、事后参考分开，人工判断仅在浏览器本地保存。

## 交付

[在线回放](http://134.175.18.101/vln/evorecoverynav_m192_memory20_20261218_01/index.html) · [单 HTML 压缩包](http://134.175.18.101/vln/evorecoverynav_m192_memory20_20261218_01/EvoRecoveryNav_M192_Memory20.zip)。在线版按需加载每条轨迹的图像，离线版为 EvoRecoveryNav_M192_Memory20.html，内嵌全部原始分辨率 WebP，在本目录对应的输出路径。中文默认，原英文可切换。直链末尾使用 #streamvln-312/53 之类的专家、任务 ID 与帧号。

按 cases.txt 取 20 条。7 条成功未报警、4 条成功报警、6 条失败报警、3 条失败漏报。共 1,184 帧，91 次监督，92 次请求。69 个子任务中 40 项在最后的 proof 有记录，按同一路线同一 at 合并，33 个岔口有 24 个保留了选择。总计 34 次写入，ASENA 40 在 F66 待定，F76 更新同一条选择。6 次无效选择回退、1 次无效进度回退都在相应面板说明。这些是模型记录，不代表语义准确率。程序只核对 20 条最终 STOP 与原始评分，14 条一致。专选样本有偏，不外推这些比例。

网页顶部的完整统计来自 confirm_M192_scored.csv 中 200 条原始 M192 监督结果。原版和纯监督均为 125/200，SR 62.5%，SPL 0.572416。按整条是否报警汇总，失败检出 55/75、成功报警 23/125。数据拆分不可混用，本轮全新在线运行的同编号轨迹会有差异。

## 生成记录

在 memory_web 下，V 指上述产物目录。gcc 编译 encode.c 链接系统 libpng 和实验已有的 libwebp，通过 LD_LIBRARY_PATH 包含同环境 pillow.libs 目录再运行 python3 -B frames.py。不做裁剪、缩放或插帧。激活 StreamVLN 环境，运行 CUDA_VISIBLE_DEVICES='' python -B extract.py，读取场景 navmesh 和前视相机对应的位姿，生成 2.5 cm 的可行走栅格、逐帧最短距离与几何对照。对照所有路线的 STOP 距离与原评分，检查原指令、动作、引用、最终进度及岔口记录匹配。使用 text.txt 的顺序翻译为 zh.txt，并在 guide.tsv 为每条记录提供关键帧和核对问题。

执行 python3 -B build.py 可重新生成全部文件。媒体未改变时可加 --reuse 复用已编码媒体。运行检查时，工作目录为 V，设置 PW、CHROME、字体路径，使用 node 指向本目录下的 check.cjs。online 检查全部轨迹，offline 在没有在线资源的单文件中载入首、尾案例，preview 留存目视检查截屏。发布按仓库文档上传 site 下的 index.html 和同级 21 个资产，publication.json 是本次记录。公网 GET 首页和第一条媒体与本地逐字节相同，ZIP HEAD 200。
