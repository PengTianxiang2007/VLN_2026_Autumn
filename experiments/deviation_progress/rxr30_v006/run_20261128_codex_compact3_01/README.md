# Codex 精简版：RxR 三条离线轨迹

比较仅修改两类输出要求后，候选资格、重复关系、有效节点序列、首次偏航报警和逐调用耗时的变化。使用 gpt-6.2-astra，medium，与冻结原版一致。通过用户指定的 Codex CLI 和登录目录，代理 http://127.0.0.1:7892。

原版来自 [Astra 10 条冻结运行](../run_20261127_04_astra62_10/README.md)。按原清单顺序分别取途中首次报警、END 首次报警、截至 END 未报警的第一例：C03（1504）、C04（6858）、C14（7076）。原清单抽样 seed 2，复用 RxR 英语 Guide 轨迹、相同原始候选与前视图。精简版从各自新会话开始串行评审，首个偏航即结束，否则审到 END；不启动导航、仿真或实走回退。

原版候选定义、三方向检查、时间窗口、区间补图、二分类和进度规则照用。去重仅输出 eligibility、relation；偏航仅输出 verdict、semantic_progress，consistent 时为中文累计进度字符串，deviated 时为 null。初始化/END 观测确认照用原格式。每次请求保留模板原文直到最终输出约定，并保留其后的图像标签。两份替换段分别为 [去重](checkpoint_output_en.txt) 与 [偏航](deviation_output_en.txt)。原始和精简版均保留实际逐轮日志与最终回答。

启动版本 `27abd48839c66f95605d59451c5bfbc19d2cb737`。实验入口 [run.py](run.py)。工作树中本次调用的源码与提示词在同名 outputs 的 `source/` 冻结，标识与哈希在 `plan.json`。从仓库根目录执行：

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu experiments/deviation_progress/rxr30_v006/run_20261128_codex_compact3_01/run.py
```

## 已按用户要求停止

2026-11-28 16:11:33 UTC 停止。已核对本次调度器 PID 99236 及在途调用 PID 126370 均退出。[停止记录](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_codex_compact3_01/stop.json)。

完成 1/3。C03（1504）两版均保留 F19、F39、F49，在 F54 首次取得 F39→F49 的偏航报警，回退目标 F39。整条评审墙钟为精简版 478.51 秒、历史原版 421.39 秒。C04（6858）已审第一个候选并将其排除，第二个候选 S02 的调用被中止，无已提交的区间判断。C14（7076）未开始。保留已有请求、响应和中止调用记录。

C03 的精简版会话初始化不含附件，仅返回 ready=true，也耗时 59.455 秒；候选资格与去重的 5 次三图调用平均 48.179 秒。已有计时涵盖 CLI 启动、代理、远端处理及返回，无法单独归因于网络。未重启实验。
