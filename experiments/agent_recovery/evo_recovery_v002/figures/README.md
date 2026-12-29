# 从正式执行记录复绘

工作目录为仓库根，X=experiments/agent_recovery/evo_recovery_v002。脚本不进入导航决策。保留真实轨迹，用 CPU 和已有 Habitat 环境读取 navmesh、重新积分，再核验对照的终局 SR 与 SPL。输出图置于项目根 EvoRecoveryNav/figures，预览在 outputs 对应 figures 目录。PDF 可缩放，PNG 可直接放入报告。

    source ../../../envs/activate-streamvln.sh
    export CUDA_VISIBLE_DEVICES='' HABITAT_SIM_LOG=quiet MAGNUM_LOG=quiet
    python -B "$X/figures/case498.py"

case498 为 12 在 05 开发首块中的一题。灰色是当前楼层的不可通行区，虚线是参考节点的折线，非规划器使用的局部通道。所有图在评测之外生成。对照 P、H 的前 84 个动作一致，P 失败且 H 成功，实际锁定的是 D，失败。轨迹序列在 12/first/episode-498/scored.json，几何统计在 case498.json。此图未使用保留组的任何信息。

在同一环境运行 python -B "$X/figures/contexts.py"。读取 controlled/summary.json，把每个冻结专家的非终局与终局样本分列。横轴为真实历史与冷启动或等槽重复图的配对成功率百分点差。误差线按场景整组 bootstrap 10,000 次，95% 百分位区间。未把两位专家的同 ID 汇总为独立样本。

04 全 109 条完成，运行其报告后，在相同环境运行 python -B "$X/figures/crossed.py"。同一条路线在两个位置各重新开始三次。图中同位置的命令分配是人工分段的离线对照，计分单位为 109 条路线，每种后缀分配覆盖 218 个位置。

10b 的完整比较运行 python -B "$X/figures/interaction.py"。线条连接同一批 41 个 ID 的边际成功数，每个条件独立从开局重放。t 与 h 均在目标区之外。右侧主对照用按题的差中差，避免把更靠近目的地本身当成交还历史的增益。

同一环境运行 python -B "$X/figures/heading_case.py" 输出开发题 1136 的同点转身图。真实来源为 12 的 second H 与 22 dev 的 V。两条到达 h=56 之前动作和坐标相同。额外 10 个左转的全程平移小于 1e-5 m，当前视图与剩余预算不同。两条指令相同，历史均为 [0,0,1,1,2,2,3,3]。H 首次靠近旧错误段是交还后第 8 步，第 17 步重新接近报警处。V 没有这两类复访。两条都因 STOP 结束。实际在线选择 D，失败。图中分支均用于事后解释。图形数据另见 heading_case.json。

同一 CPU 环境运行 python -B "$X/figures/yaw.py" 可绘制 13 的两批独立任务。横向变化同一给定接口下偏转镜头时的成功数。每条测试在返回同一物理位置后，额外六次转身再交还。主交互先在每题计算两种朝向下真实历史相对冷启的差，再在 41 条上求平均。

同一 CPU 环境运行 python -B "$X/figures/angle_rule.py" 由 28 所有单轨 actions_only.json 复算四代更新，展示实际第 875 题动作积分的局部坐标。阴影为候选角度，不代表地图视场或障碍物，不使用真实路线。动作判断该题远离，实际终局失败。角度 90° 用于第 4 块，完成后才更新到 45°。

python -B "$X/figures/probe.py" 生成 32b 的六条件首动作概率图。柱高在每一朝向内取 41 个位置的均值，每个位置只生成一次。仅在原始四个动作码内归一化。三项对比先平均每条指令的两种视角再做按建筑推断，图下列出 Holm 校正值。不可把该图解释为任务成功率。

## 1136 的等步数朝向图

2026-12-27 00:21 UTC 增补。此例与 heading_case 使用同一条指令。这里是 13 的受控纠偏，在第一次离线 t=13 介入，原有 heading_case 是自主报警 t=28 后的真实控制。不能把两次恢复的起点和交还位置混用。在 13 新组中选一例冷启与历史在对齐和侧向发生双向翻转、且六条都不触及预算的任务，满足条件的只有 1136。选择发生在看到结果之后，配图只用于解释，不能据此估计现象频率。

使用仓库根已激活 StreamVLN 的环境，python -Bu "$X/figures/replay1136.py" --gpu 物理卡号 在空卡上从头重放相机观测。不加载或调用新的导航策略，不产生任何正式评分。核对 13 的 t、h、六次额外转向，真实图、深度、位置与原记录，原始帧只进本地 outputs。完整样本和成败仍以 13 的 paired.csv 和 arms.csv 为准。原任务 seed 100。禁止把原始场景照片和 RGB 图上载。

00:38:59–00:39:34 UTC 在 4 号卡完成上述重放，首次 34 步和额外 6 步的姿态及输入散列与原运行相同。激活 StreamVLN 后用 CUDA_VISIBLE_DEVICES="" python -B "$X/figures/resume1136.py" 读出六次实走和未修改的相机图，按 navmesh 复算各停点到目标的测地距离，逐点对齐 xyz 并原样保存结果于 resume1136.json。

## 交互的分解

用同一 CPU 环境运行 python -B "$X/figures/experts.py"。读入 13 和 41 两组 summary，检查历史与冷启的朝向交互等于重复与冷启、历史与重复两项之和，输出分建筑重采样 95% 区间和双侧符号翻转 p 值。分组来自同一组室内建筑，且两个专家的 OpenNav 样本有交集。区间不反演检验，楼数少时可不一致。交互取两差之差，超过 100 个百分点也在取值范围内。

## 停步与第一次离开

在 StreamVLN 环境用 CUDA_VISIBLE_DEVICES="" python -B "$X/figures/stopping.py" 重放 49 表中 26 的 43 个近终点返回事件。图横轴最多 64 步，38 条历史与 1 条冷启在首次离开之前停下。棕色累计已经离开过的任务，两个后来又回到目标的成功也留在离开计数。完整计分沿用先前真实运行，颜色只用于描述过程。

## 真实反走的成败翻转

在 StreamVLN 环境用 CUDA_VISIBLE_DEVICES="" python -B "$X/figures/natural.py"。同方向两行对比中，蓝色标记加先前历史而成功，红色标记反向。每组以场景、数字题号排序，具体见 natural_order.csv。图只包含 40 中前后两个方向均有真实非终局回线的 47 题。大图和矢量版位于 EvoRecoveryNav/figures/natural.png、natural.pdf。

2026-12-27 02:36 UTC。alarms.py 读取 analysis/detector_pairs.csv，对比两种预警器何时提示原地重启，两次执行原生动作均已核对，共有 53 个共同报警。激活 StreamVLN，以 CUDA_VISIBLE_DEVICES="" python -Bu "$X/figures/alarms.py" 导出。差值按 MIA 减 MOON，零差一题，累计 SR 以全 297 计。

### 2026-12-27 02:55 UTC　原始传感器交还回放

本地取已披露的两个事后例子，不改变策略和成绩。运行 replay_cases.py，参数 --gpu 为物理卡号、--scratch 为仅本用户可读写的绝对暂存目录。只加载 Habitat 回放已完成的真实动作，不加载导航模型。按同一 R2R-CE 任务和 100 号种子执行。498 逐支核对原始报警和交还时动作与 RGB 前缀、深度、终局、SPL 和离目标距离。1136 逐步核对实走坐标、八帧源图、当前图和深度、终局、SPL 与距离。全部材料只用于本地项目审阅，不对外上传场景图或视频。未筛选其它任务补入。

### 交互与规则收益

在仓库根目录运行 python3 -B "$X/analysis/mixture.py" initial 后，在 StreamVLN 环境用 CUDA_VISIBLE_DEVICES="" python -B "$X/figures/mixture.py"。展示新增 41 题的两种朝向在不同权重下，假设知道人工方向处理时，按规则分配相对各个固定输入的期望结果。图中的两个最佳固定效果使用该权重下已观测的更高者，只是事后读图的分母，不是在线决策。手写角度条件仅读 25 的实走动作，选择错误可恰好补救某些题。

### 2026-12-27 03:29–03:34 UTC　回放和历史取帧

03:29:22 GPU 0 空闲，34,905 MiB；两锁空闲。仅 Habitat 逐步回放，显存预检按渲染任务 8,000 MiB，未启动导航模型或改变推理任务显存规则。本地暂存目录独占读写。03:30:15 左右完成六条轨迹复核，未添加新动作。498 P、H 的总步数 155、140，分别失败、成功。1136 的两组原文与历史依次为 86 失败、82 成功、83 成功、95 失败。后续均在 CPU 上合成，总计 2,629 帧，含 18 段中文说明。封面与停步处额外停留。生成后整片解码、核对帧数和时长。成片、SRT、SHA256SUMS 与四个定位时间见用户目录 EvoRecoveryNav/video。SRT 命名为 transcript.zh.srt，避免播放器重复显示已写入画面的文字。

从仓库根目录视需要设置 X、GPU、scratch。渲染阶段需 StreamVLN 环境，中文字体通过 PyMuPDF 内置字体导出。仅为环境兼容将字体提取命令放到单独 Python 进程。视频程序使用 imageio-ffmpeg 和 Pillow；slots.py 使用 Matplotlib，图像直接来自上述相同的 Habitat 原始序列。中文报告的 audit 图使用之后的复核结果，不向导航程序提供几何信息。

    source ../../../envs/activate-streamvln.sh
    HABITAT_SIM_LOG=quiet MAGNUM_LOG=quiet python -Bu "$X/figures/replay_cases.py" --gpu "$GPU" --scratch "$scratch"
    PYTHONPATH=/tmp/peng-evo-1226/report /usr/bin/python3 -B -c 'from pathlib import Path;import sys,pymupdf;(Path(sys.argv[1])/"china.ttf").write_bytes(pymupdf.Font("china-s").buffer)' "$scratch"
    CUDA_VISIBLE_DEVICES="" python -Bu "$X/figures/video.py" "$scratch" --preview
    CUDA_VISIBLE_DEVICES="" python -Bu "$X/figures/video.py" "$scratch"
    CUDA_VISIBLE_DEVICES="" python -Bu "$X/figures/slots.py" "$scratch"

例子 1136 的历史截止于 34 帧，释放于 40 帧。程序核对帧 0、4、8、12、17、21、25、29 的图像指纹，四个来自纠偏前、四个来自纠偏中。净转角从最后一次外部前进算，分别是 15° 与 105°。两种朝向接入同样的旧图。

## 交还时的两种角度与反馈支持

    python -B "$X/figures/support.py"
    python -B "$X/figures/handoff_rule.py" --preview
    python -B "$X/figures/handoff_rule.py"

前一张读取 analysis/support_{actions,scores}.csv，校验 35 的 175 次反走和 142 条有效标签。后一张用 40 的第 498 题已执行动作重建候选命令。转角 α 是镜头回指报警位置的夹角，β 只记末次前进以后的净转动。固定 90° 规则在第 41 个外部动作交还，α=100.85°，β=15°。左图为动作积分的估计，未使用导航网格。该例用于说明控制流，不估计 55 的成功。第二条命令只在 outputs 画零表校稿。第三条读取已封版的 42 G4，才写项目图。

12-27 06:39 UTC。semantics.py 用 38 的逐题结果，在 86 条任务上交叉位置和文本并画出每题两次匹配与两次交换的成功数差。handoff_rule.py 把 42 训练的八个计数和 498 的命令示例接起来，后者只用于图解。reconsider.py 读取 analysis/leverage44.csv 与 json，将解除平均警报需要的降幅按升序显示，与新提案带来的最大实测降幅比较。三张图按相同环境生成。

07:16 UTC，rotation_response.py 合并 43、53、54 的核验后记录。仅在三者全部出表后执行，输入为 63 个位置上预设的四种转角、三个固定交还输入和两位接手专家。
