# Sol xhigh 纠偏交还 StreamVLN · R500

从冻结 15 例选择原版失败、Sol 全程接管成功且余下指令跨房间的 R500（episode 7234）。按冻结原生动作重放至首次报警 F76，seed 100，所有后续控制器共享 300 步预算和原生 Habitat 评分。最多三次干预，每次交还重置策略与监督。保留原批 Qwen 六帧选点、去重和区间偏航判断。模型为 gpt-6.2-sol xhigh，物理 GPU 1，私密交互输入密钥。源版本和未提交实现快照见输出 manifest.json 和 source/。

```bash
frozen=/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/outputs/deviation_progress/rxr30_v006/run_20261201_online_qwen50_timing_01
root=outputs/agent_recovery/rxr_harness_v001
python3 scripts/run_rxr_recovery_harness.py --case "$root/run_20261203_sol_xhigh_parallel15_01/inputs/R500" --output "$root/run_20261203_sol_handoff_r500_01" --gpu 1 --model gpt-6.2-sol --effort xhigh --responses-endpoint https://cf.api.fan/v1/responses --handoff-supervision "$frozen/config.json"
```

重跑使用新目录。每次交还及改写指令见 intervention_XX/handoff.json，重置后的导航和监督见 streamvln_XX。

Sol F118 交还，已移动 42 步。随后权重配置解析失败，尚无正式评分。保留首次轨迹与改写指令。[续接 02](../run_20261203_sol_handoff_r500_02/README.md)。
