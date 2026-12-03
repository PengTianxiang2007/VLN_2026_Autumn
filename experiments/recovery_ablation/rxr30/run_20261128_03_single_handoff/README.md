# 单次支路纠错后由 StreamVLN 独立续航

沿用前序 run_20261128_02_branch_handoff 的 10 个 case、首次报警和物理纠错、交接位姿、原指令与首次交接的改写指令。GPU0 原指令、GPU1 改写指令，均重置模型记忆。前序两组结束后启动。本版重放动作前缀计入 Habitat 路程，自交接起只调用 StreamVLN，直到 STOP 或首次报警后的累计 240 个移动动作。保存每步动作、位姿、耗时和正式评分，技术异常单列。直接比较各 case、各指令在有无后续监督时的差异。调度命令 python3 -B scripts/run_rxr_single_handoff.py submit，同名输出目录 queue.json、status.json 为状态。前序工作目录异常的九条已从同一冻结清单恢复，原技术错误保存在前序 parallel/resume_01。
用户已取消剩余 StreamVLN 导航与队列，GPU0 模型已停止，保留评分和在途记录。
