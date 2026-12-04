# Sol xhigh 纠偏交还 StreamVLN · R500

从冻结 15 例选择原版失败、Sol 全程接管成功且余下指令跨房间的 R500（episode 7234）。按冻结原生动作重放至首次报警 F76，seed 100，所有后续控制器共享 300 步预算和原生 Habitat 评分。最多三次干预，每次交还重置策略与监督。保留原批 Qwen 六帧选点、去重和区间偏航判断。模型为 gpt-6.2-sol xhigh，物理 GPU 1，私密交互输入密钥。源版本和未提交实现快照见输出 manifest.json 和 source/。

```bash
frozen=/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/outputs/deviation_progress/rxr30_v006/run_20261201_online_qwen50_timing_01
root=outputs/agent_recovery/rxr_harness_v001
python3 scripts/run_rxr_recovery_harness.py --case "$root/run_20261203_sol_xhigh_parallel15_01/inputs/R500" --output "$root/run_20261203_sol_handoff_r500_02" --keep-streamvln --resume-first-handoff "$root/run_20261203_sol_handoff_r500_01" --gpu 1 --model gpt-6.2-sol --effort xhigh --responses-endpoint https://cf.api.fan/v1/responses --handoff-supervision "$frozen/config.json"
```


按 01 的实际动作与逐步位姿核验续接同一 episode。补齐原生 AutoConfig 加载；按用户要求评分后保留已加载 StreamVLN，关闭本次仿真。

完成。R500 移交版 SR 1/1（100%）、平均 SPL 0.4562；同 seed 原版 0/1（0%）、平均 SPL 0.0000。进行中 0、正式技术跳过 0。01 在首次交还后技术中断，02 按位姿逐动作核验恢复。F76 至 F118 纠偏 42 步；交还一次，StreamVLN 续走 43 步后原生 STOP，距目标 0.96 米。监督重新从本段 F0 开始；见[逐例摘要](summary.json)。GPU 1 的 StreamVLN 按要求保留，PID 1802342，仿真关闭。仅验证一例、一次实际移交。
