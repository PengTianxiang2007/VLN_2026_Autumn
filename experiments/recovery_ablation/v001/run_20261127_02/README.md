# 45例三组恢复消融：保留已加载场景的启动接续

2026-11-27。沿用[运行01的完整协议](../run_20261127_01/README.md)：45例/18场景、GPU0、7892、Astra medium、同case三组预算一致、场景/case/组集中调度，九例历史恢复只复用。用户已授权正常开始后交后台。

运行01的首个C02/full已完成场景加载及原登记F42摆位，随后在清空控制历史时遇到叶控制器sub_controllers=None，零个恢复动作、无新增评分。旧输出、异常与源码快照保留。修正为将None视作无子控制器；并在保留解释器中重载项目工具桥接模块，兼容昨日缓存的旧serve接口。接续直接使用已加载的0036场景，不重启仿真或重新加载该场景。

本轮输出 `outputs/recovery_ablation/v001/run_20261127_02/`。状态为status.json、simulator.json、summary.json；正式成绩逐例写score.json。新旧运行编号独立，原九例结果未覆盖。

```bash
VLN_ROUTE_ABLATION_RUN=run_20261127_02 .runtime/crossing_vllm27/bin/python -B scripts/run_route_ablation.py --prepare
VLN_ROUTE_ABLATION_RUN=run_20261127_02 .runtime/crossing_vllm27/bin/python -B scripts/run_route_ablation.py --launch
```

启动前复用完整方法SR6/9（66.67%），平均SPL区间0.3772808135–0.3783198501；配对原版SR0/9（0%）、平均SPL0。两组消融暂无，已评分0条。技术中断不计导航失败。历史起点时序与SPL区间限制沿用运行01记录。

09:54 UTC：首个C02/full在原位重置时因SingleArticulation不支持额外的set_joint_position_targets调用而停止，零恢复动作、无新评分；原场景保留，改为[运行03](../run_20261127_03/README.md)接续。
