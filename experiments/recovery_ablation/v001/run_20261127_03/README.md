# 45例消融：原生关节摆位接口接续

2026-11-27 10:56 UTC本轮因C03/uniform偏航评审请求10次尝试耗尽退出。13/135项已评分，完整组8/11（72.73%）、平均SPL 0.37863–0.38027，原版0/11（0%）、平均SPL 0；均匀组1/1（100%）、平均SPL 0.42969–0.43958，终点组1/1（100%）、平均SPL 0.29542，两者原版均0/1（0%）、平均SPL 0。1项技术中断，没有追加评分。后续按用户确认，11个具有完整方法评分的case整例排除，[运行04](../run_20261127_04_dual34_astra62_240/README.md)从余下34个case重新开始三组。

沿用[运行01的固定实验协议](../run_20261127_01/README.md)和[运行02的常驻进程兼容修正](../run_20261127_02/README.md)。45例/18场景，GPU0保留仿真1548476，7892、Astra medium，同case三组预算一致，九例历史恢复复用。原0036场景保持加载。

运行02在C02/full零动作摆位时发现实际SingleArticulation没有set_joint_position_targets接口。移除该多余调用，沿用昨日已验证的set_joint_positions/set_joint_velocities；摆位期间不推进物理，实际动作前由原生控制器设置动作目标。旧两次技术尝试、快照和日志全部保留，未新增导航评分。

```bash
VLN_ROUTE_ABLATION_RUN=run_20261127_03 .runtime/crossing_vllm27/bin/python -B scripts/run_route_ablation.py --prepare
VLN_ROUTE_ABLATION_RUN=run_20261127_03 .runtime/crossing_vllm27/bin/python -B scripts/run_route_ablation.py --launch
```

输出outputs/recovery_ablation/v001/run_20261127_03；status.json、simulator.json、summary.json为实际状态。full复用SR6/9（66.67%）、平均SPL0.3772808135–0.3783198501；配对原版0/9（0%）、平均SPL0。两组消融暂无，已评分0条。正常进入恢复工具后交后台，不人工持续跟踪。

## 启动确认与后台交接

2026-11-27 09:55:43 UTC启动，后台调度PID 2329238，GPU0常驻仿真PID 1548476。首任务C02/full（kujiale_0036_3_2）已从F42登记位姿进入真实恢复，确认时已有23次工具调用，包含前进、左转；恢复stderr为空，未出现halt.json。已正常开跑，按用户要求停止人工持续查询，不等待首条评分或全部评审结束。

摆位读回verified=true，placement_ticks=0、scene_reused=true、scene_loads=0；沿用已加载0036场景。后续按场景→case→实验组执行，同场景复位机器人与独立任务状态，跨场景才载入场景。

交接时正式评分仍为历史复用九例：full SR 6/9（66.67%），全部九例平均SPL区间0.3772808135–0.3783198501；逐episode匹配seed 2原版SR 0/9（0%）、平均SPL 0。uniform及terminal各自与配对原版的SR、平均SPL均暂无，已评分0条。进行中1条；本运行技术跳过0条，之前两次启动技术失败单列保留，不计导航失败。历史结果时序差异和SPL区间限制见固定协议，不作为严格统一协议的最终消融结论。
