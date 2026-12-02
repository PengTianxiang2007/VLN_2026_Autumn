# 34例双卡恢复消融，GPT-6.2 Astra，240步

2026-11-27 13:48 UTC，用户取消34例双卡消融。两路调度、仿真及评审子进程已退出，保留28/102项正式评分。完整方法2/10（20%）、平均SPL 0.0778–0.0793；均匀组4/9（44.44%）、0.2226–0.2242；终点组3/9（33.33%）、0.1625。配对原版分别0/10、0/9、0/9（均0%，平均SPL 0）。C34/full、C12/uniform取消时在途，未评分；其余72项未启动。旧C33技术中断独立保留。

2026-11-27：[GPU0 C33 网络中断接续](../run_20261127_05_gpu0_resume_c33/README.md)，GPU1沿用04，已有正式评分保留。

从[上一轮45例](../run_20261127_03/README.md)移除已有完整方法正式评分的11例，余34个不同的seed 2 episode。每例均跑完整方法、等有效节点数的均匀组、仅终点一次评审组三组，共102项。本轮单独统计，起始正式评分均为0条，当前和配对原版SR、平均SPL均暂无。

完整方法沿用冻结主批次的已有偏航判断，来源模型逐例记录，C05、C09补评。每个新请求和每次恢复使用gpt-6.2-astra / medium，走用户7892代理。每次恢复限240次移动，观察和结束声明不占移动预算。节点数按完整方法去重后保留的节点计算，END单列。其余评审、恢复、时序和原生评分沿用[固定协议](../run_20261127_01/README.md)。无报警沿用该episode的原版正式成绩，技术中断不计导航失败。

两卡各17例。GPU0场景顺序0036、0232、0234、0128_fix、0113、0294、0258、0285；GPU1顺序0226、0147、0165、0257、0123_fix、0243、0259、0290。同scene和case均不拆卡。复用两台保留的Isaac进程；同场景复位机器人、清除控制器历史、重设任务与原生指标，只有换场景才加载环境。两条调度队列的jobs、状态和输出各自独立，技术异常保留证据并停止本队列。

```bash
export VLN_ROUTE_ABLATION_RUN=run_20261127_04_dual34_astra62_240
.runtime/crossing_vllm27/bin/python -B scripts/run_route_ablation.py --prepare-dual
VLN_ROUTE_ABLATION_GPU=0 .runtime/crossing_vllm27/bin/python -B scripts/run_route_ablation.py --launch
VLN_ROUTE_ABLATION_GPU=1 .runtime/crossing_vllm27/bin/python -B scripts/run_route_ablation.py --launch
```

完整清单和实际场景顺序见manifest.json。同名outputs目录中的source_manifest.json、source.diff和source/记录实际Git提交、差异及源码。两路实际状态见gpu0/status.json、gpu1/status.json，三组配对成绩见顶层summary.json，含失败任务，中途恢复的前缀路长只能界定时保留SPL区间。

12:32 UTC正式启动；GPU0调度2400784、仿真1548476，C01/full无偏航，已沿用原版正式评分（当前与原版均SR 0/1、0%，平均SPL 0），已进入C01均匀节点评审。GPU1调度2400790、仿真1548482，已接收C24/full F70的摆位及恢复任务。此快照中两消融组及对应原版均暂无，已评分0条。
