# 单卡 Habitat 并发容量测试

GPU0；先并发三路，再保留三路并加入第四路。使用本轮 30 例中 GLB 文件最大的四个不同场景、原 RxR 配置与 Habitat seed 100。各进程加载原生环境，读取登记坐标同时渲染 RGB 和深度，核对前视 RGB 与历史帧。采样 nvidia-smi 设备显存；不调用导航策略或 Codex，不计导航成绩。启动命令为 python3 experiments/inverse_rollback/rxr_codex/capacity_20261127_01/probe.py。输出位于 outputs/inverse_rollback/rxr_codex/capacity_20261127_01。

3 路及 4 路均通过。共同渲染窗口分别为 5.94 / 5.95 秒，合计渲染 6378 / 8273 帧；设备显存采样最高值分别为 2397 / 2973 MiB，最少可用 43069 / 42493 MiB。每个登记位姿 RGB 的最大平均像素差为 0。测试进程全部退出，GPU0 占用回到 0 MiB（可用 45466 MiB）。此记录只反映 Habitat 并发渲染容量。
