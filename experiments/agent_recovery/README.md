# 外部 Agent 独立 R2R 纠错

2026-12-26 · [EvoRecoveryNav v002](evo_recovery_v002/README.md) 截至 2026-12-27 12:17 UTC，实验 64 的 OpenNav-100 同 M192 对照完成。原版 52/100（SPL 0.4558），机械回退冷启 55/100（0.4285），补本题历史 54/100（0.4299），原 V2 主动恢复 69/100（0.5492）。两项楼宇检验校正后 p 均为 0.25。400 条轨迹已复核，5 张卡全部释放。其余研究保持暂停。

2026-12-22 · [StreamVLN 第一层 RSI，OpenNav 开发集 50 条](evo_recovery_v001/run_20261222_rsi50_01/README.md) 已启动。固定 50 条，G0 至 G4 各跑一轮。Codebot Sol high 在线恢复，个人 Codex Astra xhigh 整轮复盘并更新 R1–R5。进展按输出 status.json 与各代 scored.json 汇总。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](evo_recovery_v001/run_20261221_async20_success_01/README.md) 预选原版成功 20 条，全部再次成功。扣除 STOP 相关等待，平均途中等待 9.92 秒，增幅 46.05%。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](evo_recovery_v001/run_20261221_async40_01/README.md) 40 条计划已取消，未进入评测。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](evo_recovery_v001/run_20261221_async10_01/README.md) OpenNav-100 前 10 条已完成。原版与异步版均为 3/10（30%），平均 SPL 0.260090。49 个普通窗口均与移动重叠，43 次等到下一检查点。

2026-12-18 · [M192 在线恢复与冻结专家交还](evo_recovery_v001/run_20261218_m192_01/README.md) 已按用户要求停止迭代。H9 在开发区 50 个任务 × 双专家中，原版 63/100（63%，平均 SPL 0.572275），恢复后 69/100（69%，平均 SPL 0.597599），救回 7、误伤 1。未启动恢复留出评测。

2026-12-16 · [EvoRecoveryNav v001](evo_recovery_v001/README.md) 新增单任务监督、最小干预、同前缀配对和盲验收。未加载跨任务记忆。见[专家适配验证](evo_recovery_v001/run_20261216_adapters_01/README.md)。

[ASENA + 自建 Harness，单队列三进程评测](opennav100/run_20261213_terra_w7_shared_01/README.md) 于 2026-12-13 10:56 UTC 因 Terra 账号额度不足中断，GPU 已释放。冻结 W7，已评分 93/100。原版 ASENA 为 73/93（78.49%）、SPL 0.7332，自建版 80/93（86.02%）、0.7737，Codex 第八轮 81/93（87.10%）、0.7732。剩余 7 个任务待续跑。

[ASENA · Sol 六轮 RSI](opennav100/run_20261212_asena_sol_xhigh_rsi6/README.md) 2026-12-12 21:17 UTC 完成六轮，本组 ASENA 和 Qwen 均已释放。第 6 轮成功 86/100（86%），平均 SPL 0.7627。同批 ASENA 原版成功 76/100（76%），平均 SPL 0.7063。

[ASENA-VLN-4B · OpenNav100 Terra RSI](opennav100/run_20261212_asena_rsi6/README.md) 2026-12-12 18:40 UTC 完成全部十轮。第 10 轮成功 86/100（86%），平均 SPL 0.7482。第 8 轮两项最高，成功 88/100（88%），平均 SPL 0.7579。同批 ASENA 原版成功 76/100（76%），平均 SPL 0.7063。

[OpenNav100 十轮 RSI v2，仅用成功标签复盘](opennav100/run_20261212_success_only_rsi6/README.md) 已于 2026-12-12 UTC 暂停在第 7 轮，45 例已评分，剩余 55 例保留在队列。

[OpenNav100 六轮 RSI](opennav100/run_20261212_terra_fast_rsi6/README.md) 已于 2026-12-12 08:21 UTC 按用户要求停止，保留原始输出。

[RxR 独立 recovery harness 与 DeepSeek 单例验证](rxr_harness_v001/README.md)

[自建 harness 的三条 DeepSeek 预算终止记录与补评](rxr_harness_v001/run_20261203_direct_deepseek_budget_debug3_01/README.md)。

2026-11-21 [Recovery 两阶段同模型对照 · v006 全部 47 例](branch_instruction_v001/run_20261121_02_paired47/README.md)完成。Qwen 两阶段生成 43 条指令，DeepSeek 两阶段生成 45 条；各 47 份有效回答。[双语对照回放](http://134.175.18.101/vln/recovery_instruction_v001_paired47_web_20261121_01/index.html)已发布。

2026-11-21 [Recovery 第二次调用 v001 · DeepSeek 十例](branch_instruction_v001/run_20261121_01/README.md)完成。十例各输出一条替代支路和一句 8–12 词的英文局部指令，全部排除第一次匹配的已走支路。仅做离线指令生成。[双语回放](http://134.175.18.101/vln/recovery_instruction_v001_deepseek10_web_20261121_02/index.html)已发布。

2026-11-21 [DeepSeek v1 全部 47 例](branch_review_v001/run_20261121_04_deepseek47/README.md)完成，45 例并行新跑、2 例复用，47 份原答格式有效，共 111 条支路。[统一对照网页](http://134.175.18.101/vln/recovery_branch_models_v006_47_web_20261121_02/index.html)已发布，支持勾选模型，回放标记仅取 v006 有效节点。

2026-11-21 [Recovery v1.1 两例试跑](branch_review_v001.1/run_20261121_01/README.md)完成。逐视图候选和跨视图分组可追溯；Qwen 在 C50、C07 均合并了右视图候选，未保留独立右支路。GPU3 原服务已回到待用状态。

2026-11-21 [DeepSeek 两例并行复核](branch_review_v001/run_20261121_03_deepseek2/README.md)完成。v006 C50、C07 复用原七图和 Prompt，两例均返回格式有效的结果，且均列出右前方支路。

2026-11-21 10:43 UTC，[v006 全部回退节点的第一次调用](branch_review_v001/run_20261121_02_all47/README.md)完成。已处理 47/47 个回退节点，其中新增 37 例、复用 10 例。格式有效 47 例，共列出 101 条支路，匹配到此前所走支路 47 例、模型回答不确定 0 例。

2026-11-21 09:20 UTC，[Recovery 第一次调用 v001 十例](branch_review_v001/run_20261121_01/README.md)完成：按用户指定使用 v006 的 C42、C46、C49、C50、C07、C05、C09、C10、C20、C21，GPU3 Qwen27B，每例固定七图且不输入任务指令。10/10 格式有效，模型共列 24 条支路、10 次 identified；无准确率评分。没有第二次指令调用或导航，GPU3 模型按要求继续保留。[双语可视化已发布](http://134.175.18.101/vln/recovery_branch_review_v001_ten_web_20261121_02/index.html)，支路清单、此前所走支路与七图证据醒目展示，附完整离线包。

2026-11-21：[Recovery 第一次调用 v001](branch_review_v001/README.md)已整理为独立草稿：节点 ±70°／0° 三图，加 C+2、+5、+8、+10 四张原生前视，共七图；一次识别当前直接可选支路和此前已走支路，明确排除建立在另一项选择之上的后续分叉。中英文 Prompt、输入协议与输出 Schema 已保存。用户明确本次只编写版本，不运行模型；第二次 R2R 指令调用尚未定义。

**当前最优 prompt：v007（用户于2026-11-08指定）。** [英文](r2r_v007/prompt_en.txt) · [中文](r2r_v007/prompt_zh.txt) · [七例运行结果](r2r_v007/run_20261108_01/README.md) · [版本索引](current_best.json)。此标记针对指令生成审阅，未验证实际恢复导航；后续以此版为当前参考，不自动重跑。

[首版七例部署](r2r_v001/run_20261107_01/README.md)：复用选路，清空StreamVLN记忆，局部任务。

2026-11-07：用户明确停止七例v001部署队列，原因是指令过长并延伸至房间/后续路线；向已核验主管1855535发送SIGTERM。旧七条结果保留且不执行。新最小局部纠正prompt见 experiments/agent_recovery/r2r_v002/，仅方向输入，未调用模型或导航，不自动重启。

2026-11-07：局部纠正prompt v003已保存于 experiments/agent_recovery/r2r_v003/，限制关键分支纠正的移动范围，允许必要的靠近＋转向＋少量前进；取代v002机械方向映射，仅文本修改，无模型或导航运行，v001保持取消。

2026-11-07：用户授权v003七例局部纠正prompt生成，准备后台运行；记录 experiments/agent_recovery/r2r_v003/run_20261107_01/README.md。Qwen27B、原选路＋C帧画面，7次请求，无导航/仿真。

2026-11-07：v004局部导航prompt已保存于 experiments/agent_recovery/r2r_v004/，仅当前画面＋已选方向＋局部入口描述，删除原任务路线字段、实验背景与固定动作示例。仅供审阅，无模型/仿真调用；旧运行器未接入新版。

2026-11-07：v005七例新prompt生成已准备后台资源等待；见 experiments/agent_recovery/r2r_v005/run_20261107_01/README.md。使用C画面＋原选择方向＋分支视觉landmark，不传任务或旧route_description；当前无可准入GPU，等待24小时以内，未运行模型/导航。

2026-11-07：按用户要求准备v005 Qwen3-4B现有服务文字版七例；接口HTTP401，自动审批拒绝读取他人凭据，推理0/7。见 experiments/agent_recovery/r2r_v005/run_20261107_02_qwen4b_text/README.md。原27B资源等待队列保留。

2026-11-07：用户切换DeepSeek多模态，v005/run_20261107_03_deepseek准备七进程并行，复用原图文输入。原Qwen27B资源等待队列已停止；Qwen4B未调用。密钥仅内存传递，无导航或仿真。

2026-11-07：v006 DeepSeek七例多模态新prompt对比已准备，除prompt外请求逐项一致；见 experiments/agent_recovery/r2r_v006/run_20261107_01/README.md。七进程各一次，无导航/仿真。

2026-11-08：v007最新简短prompt七例DeepSeek图文并行准备完成，仅更换prompt；见 experiments/agent_recovery/r2r_v007/run_20261108_01/README.md。无导航/仿真，v006保留。

2026-11-08：v007全量34点/33轨迹重新生成已准备，34独立进程，全部新调用（含旧七例），DeepSeek多模态；见 experiments/agent_recovery/r2r_v007/run_20261108_02_all34/README.md。上游11/31格式问题保留，不重新选路；未启动导航/仿真。

2026-11-08：全量run_20261108_02_all34已完成34/34，实际请求重建/原答核验通过，34请求区间并行、worker全部退出。原七例重跑7/7一致；15方向表述与34移动终点待复核，无导航结果。
