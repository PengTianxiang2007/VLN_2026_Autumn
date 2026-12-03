# Tool v2 · Codex + DeepSeek Flash 五例恢复

已完成 5/5 例，技术跳过 0 条。按相同 episode 和 seed 100 配对，Tool v2 的 SR 为 2/5（40%），平均 SPL 0.3858；原版 StreamVLN 的 SR 为 3/5（60%），平均 SPL 0.5942。R393、R165 成功，R109、R311、R383 失败。最后一例 R383 移动 194 步后主动停止，距目标 20.30 米。五个进程均正常退出，GPU 1 已释放。[逐例评分与汇总](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01/cases/summary.json)。

用 Codex 直接调用 RxR MCP Tool v2。step 可指定重复次数 count 和回传图像的 1-based 步序号 show。默认只回传最后一张，空列表只回传状态。单步默认行为、原生动作、STOP 和三项读取工具沿用既有协议。每一步保存 PNG，每个成功的 step 工具调用记录实际执行次数和返回帧号。

与之前的五例逐条匹配：R383、R393、R109、R311、R165。复用原始完整组 prompt、checkpoint JSON、报警位姿、历史帧、Habitat seed 100、300 原生移动预算、DeepSeek Flash medium、指定 Codex 登录及直调 MCP 模式。工具说明由 MCP schema 提供。控制器使用本次冻结目录为工作目录。既有 V1 五进程启动器调度本次五例。

```bash
python3 experiments/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01/run.py \
  --rxr-root /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn \
  --output outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01 --gpu 1
```

已在 GPU 1 启动，五个 Codex 会话均已在报警帧接管并调用工具。R165 实际使用 count=4、show=[4]，F12–F15 四步执行后只返回 F15；R311 使用 count=2、show=[2]，只返回 F18。启动确认时当前版和配对原版 SR、平均 SPL 均暂无，已评分 0 条。测试通过 MCP stdio 验证了多图、空列表、默认末图和旧式单步四种调用。

[Tool v2 版本与源码哈希](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01/tool_version.json) · [五个进程](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01/cases/workers.json) · [R165 选帧记录](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01/cases/R165/tool_v2_calls.jsonl)。各例评分在 cases/<case>/result.json，全部退出后由调度进程生成 cases/summary.json。
