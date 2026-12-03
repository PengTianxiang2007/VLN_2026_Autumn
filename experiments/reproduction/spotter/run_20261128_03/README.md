# Spotter RoboCasa 两例闭环与 RGB 时间轴
启动版本 27abd48839c66f95605d59451c5bfbc19d2cb737，上游 Spotter 7870559354b77e845f7bb72f6f4ea7bddf5e195c。本目录保存本轮入口和计时采集源码。任务见 cases.txt，取五例对照前两例，同 seed 和 episode 复用正式 control。执行官方 judge_driver_v7.sh，SCREEN=1、ASYNC_SCREEN=2、ASYNC_K=2、WINDOW=2、1.8 倍预算、零样本、冻结经验库、禁止重置，允许完整评审与干预。GPU0 提供 Cosmos 和仿真；GPU1 复用 49049 的 route53-qwen27b，保留其进程和原服务参数（16384 上下文、10 图、1 并发）；快筛适配只替换模型别名，评审沿用官方默认最近 3 轮。
运行命令为 python3 experiments/reproduction/spotter/run_20261128_03/run_two.py。RGB 记录原生三路观测和采集时刻。输出目录 outputs/spotter/run_20261128_03。启动中，尚无本组正式评分。

首次尝试在牛油果任务窗口 5 首次完整评审止步。快筛 risk=9，官方完整输入 14059 tokens，最大输出请求 3000，当前服务上下文 16384，HTTP 400。该尝试无正式评分，日志与 28 组三视角观测保留。接续仅运行第二条，命令前缀 SPOTTER_ATTEMPT=doors SPOTTER_CASE=CloseDoubleDoor:500:19，独立输出目录 doors。

柜门接续在窗口 9 的 risk=8 后同样遇到 16384 上下文上限，无正式评分。用户已授权在确认空闲后重启 GPU1 同一 27B 并保留。新运行 long2 从头跑原两条，保留端口、别名、权重和官方请求预算，服务上下文改为 131072，按五例方案保留最近 20 轮与每提示最多 60 图。命令为 python3 experiments/reproduction/spotter/run_20261128_03/resize_service.py 成功后以 SPOTTER_ATTEMPT=long2 运行 run_two.py。

后台交付入口 finish_replay.py 等待 long2 正式评分完成标记，随后自动导出双语 RGB 图片、视频、时间轴并按标准入口发布。交付状态与最终经验证的网址见 outputs/spotter/run_20261128_03/delivery.json。

后台交付失败，原因见 outputs/spotter/run_20261128_03/delivery.json 和 delivery.log。
