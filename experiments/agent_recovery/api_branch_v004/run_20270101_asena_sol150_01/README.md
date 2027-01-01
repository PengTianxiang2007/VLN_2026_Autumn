# ASENA × GPT-6.2-Sol 无 RSI 消融

2027-01-01 09:44 UTC 完成，已通过验收。外部模型 gpt-6.2-sol，推理强度 high，服务等级 default。导航种子 100，监督器种子 2，500 步含 STOP，最多 3 次干预。

[固定任务](ASENA_R2R150.csv)来自 R2R-CE val_unseen，覆盖 11 栋建筑。原生 N 和完整 V 按 ID 取同一批 150 题，分别成功 97 条和 115 条。七组[实验矩阵](ablation_matrix.csv)各 150 条，共 1,050 条。见[主表](summary.csv)和[配对差异](contrasts.csv)。

- A1 保持原指令、清空专家会话并重启。A2 仅改写，可转向但不可前进。A3 优先回退，无法确认可回退位置等情况下按规则改写。A4 确认后完全接管至终局，可自行 STOP。
- B1 仅 STOP 报警触发复核，B2 仅路线报警触发复核，B3 保留复核但去掉误报否决。
- C 按固定顺序取最多 30 个首次复核为 deviation 或 uncertain 的任务。共有 [29 个点](C/episodes.txt)，每个点分别运行 N、A1、A2、A3、V，一次干预后不再复核，共 145 条接续。检查前缀、提案、生成次数和预算。见[同点汇总](C/summary.csv)和[逐点结果](C/points.csv)。

原始记录位于 outputs/agent_recovery/api_branch_v004/run_20270101_asena_sol150_01。V 的 150 个参考结果及复核证据由 design.py 的 SOURCE 定位，N 的参考位置见 metrics.py 的 NROOT。原始方法清单和共享代码供本实验核验。
