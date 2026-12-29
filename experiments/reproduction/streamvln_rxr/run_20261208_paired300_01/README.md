# StreamVLN 配对 NavGPT3 的 RxR 300 例

复用 [NavGPT3 冻结清单](../../navgpt3_rxr/run_20261207_paired300_01/episodes.json) 的全部 300 条英语 Guide val_unseen episode，按原顺序运行，Habitat seed 100。使用 StreamVLN R2R v1.3、本仓库的原生 policy_segment、动作与评分，模型保持前视 RGB-D 输入，原生上限 500 步。源码基线 85b1f9e5bc3c761b07554b3c90387851a56120be，运行与采集入口见 [run.py](run.py)。

每个动作边界（含初始和终止状态）保存前、右、后、左四张 400×400 原始 PNG，水平视场 120°，相机高度 1.25 米。另存策略实际使用的前视相机 RGB（640×480）。trace.jsonl 按步记录动作、机器人和前视相机的世界坐标 XYZ、WXYZ 四元数、航向（弧度）、UTC 与单调时钟时间。每例分别统计策略计算、仿真动作、观测写入和总墙钟耗时，模型启动单独计时。两种模型各自沿自己的轨迹导航。

北京时间 12 月 8 日 14:30 在 GPU 1 确认首例 1860 正常导航。已逐条核对第 0 至 49 步的图像路径、位姿及耗时。第 0 步与 GPU 6 上 NavGPT3 的世界位置和朝向一致，四个对应视角的解码 RGB 像素均完全相同。

在新服务器上加载 PengTianxiang/env/activate-streamvln.sh 后，用该环境的 python 运行本目录 run.py。默认选择 GPU 6 以外有足够显存的卡，实际 GPU 和进程记入 [批次状态](../../../../outputs/reproduction/streamvln_rxr/run_20261208_paired300_01/batch.json)。[逐例输出和轨迹](../../../../outputs/reproduction/streamvln_rxr/run_20261208_paired300_01/) · [成绩与耗时](../../../../outputs/reproduction/streamvln_rxr/run_20261208_paired300_01/summary.json)

12 月 8 日北京时间 15:35，按用户要求将 StreamVLN 从 GPU 1 切至 GPU 6。启动命令为 `VLN_TIMING_REPLAY_EPISODE=6003 python -Bu run.py --gpu 6`。65 条正式结果已归档索引。单独计时复测 6003（seed 100）后，从未评分的 4044 开始续跑，保留此前未完成的轨迹。复测写入批次下的 `gpu_timing/gpu_6/6003/`，独立于正式评分。换卡前记录见 [原始计时](../../../../outputs/reproduction/streamvln_rxr/run_20261208_paired300_01/swap_20261208_gpu1_gpu6/before_6003.json)。

StreamVLN 两次均为 67 步且成功，整条墙钟耗时从 27.03 秒增至 31.87 秒，策略耗时从 16.22 秒增至 18.94 秒。前 9 个位姿状态相同，后续轨迹有差异。复测未重复计入正式成绩，两组已在新卡续跑。[换卡前后计时对照](../../../../outputs/reproduction/navgpt3_rxr/run_20261207_paired300_01/swap_20261208_gpu1_gpu6/episode_6003_comparison.json)
