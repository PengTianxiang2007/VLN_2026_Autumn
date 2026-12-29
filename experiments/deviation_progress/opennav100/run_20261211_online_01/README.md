# OpenNav100 单轮在线监督

2026-12-12 21:17 UTC，Sol 六轮结束后已按要求释放 GPU 5、7 上的两路 Qwen 服务。驻留结束，状态为 `completed`。

2026-12-12 08:26 UTC，按用户要求解除两路 StreamVLN 驻留。GPU 1、3 上的基线进程均正常退出，保留全部结果。GPU 5、7 的 Qwen 服务继续供 RSI v2 使用，状态已更新为 `completed_qwen_resident`。

两个独立的 StreamVLN 进程各运行清单中的 50 条任务，分别接入独立 Qwen 27B FP8 服务。StreamVLN 从任务起点决定所有动作；Qwen 异步选择节点、去重并判断偏航。使用初始至终止帧，沿用六帧窗口和最多两个窗口的超前量。导航模型按进程加载，跨任务复用，按例重置状态。无外部接管和轮间经验更新。

数据取自 [MIP 冻结的 OpenNav100 清单](https://github.com/jianzhou0420/MIP/blob/52a3c1d66d83134e94bbf32e9faad1951a347f5a/splits/manifests/r2r_val_unseen_rand100.json)及同一提交的 rand100、rand100_gt 文件，采用标准 R2R-CE val_unseen 的起始朝向与参考轨迹。Habitat seed 100，Qwen seed 2，R2R 原生 500 步上限和 3 米成功阈值。两路按清单奇偶分片，各自沿原生 evaluator 的场景顺序推进。

在新服务器加载 envs/activate-streamvln.sh 后执行本目录 run.py。采集与进度见[本次输出](../../../../outputs/deviation_progress/opennav100/run_20261211_online_01/)。lane0 和 lane1 中的 result.json 逐例追加。每例 capture 下的 trace.jsonl 将动作编号、前视 RGB PNG、原始深度 NPY、机器人和相机世界位姿（XYZ、XYZW 四元数和角度制航向）、终止和碰撞标记对应到同一步，qwen_supervision 下保留判断和计时。两路已完成的任务均由原生 result.json 去重。

本批次按用户要求在完成后保留两路 Qwen 和两路 StreamVLN。正在运行的 worker 由 retain.py 在各自完成正式评分、打印原生汇总后保持驻留，监督服务继续监听原端口。运行中请通过 status.json 和各路 result.json 查询进度；每路完成后由驻留监视器发布可读的 summary.json，全批完成状态为 completed_models_resident。StreamVLN 保留的是本轮 evaluator 及其显存权重，没有开放新任务接口。
