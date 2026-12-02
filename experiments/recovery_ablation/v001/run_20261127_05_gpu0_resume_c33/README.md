# GPU0 C33 断线接续

2026-11-27 13:48 UTC，用户取消34例双卡消融。两路调度、仿真及评审子进程已退出，保留28/102项正式评分。完整方法2/10（20%）、平均SPL 0.0778–0.0793；均匀组4/9（44.44%）、0.2226–0.2242；终点组3/9（33.33%）、0.1625。配对原版分别0/10、0/9、0/9（均0%，平均SPL 0）。C34/full、C12/uniform取消时在途，未评分；其余72项未启动。旧C33技术中断独立保留。
沿用运行04冻结的34例、seed 2、双卡分场景、三组、gpt-6.2-astra medium、7892与240步协议。仅接续GPU0；GPU1继续使用运行04的活跃队列。GPU0原九项正式评分按原目录引用，不重跑。C33/full 原尝试F140开始、80步后发生WebSocket连接错误，随后工具无进展保护终止，无评分；旧日志原位保留。新尝试从同一个登记状态重新摆位，以独立尝试评分，不拼接两次动作。复用原仿真1548476。
启动命令：VLN_ROUTE_ABLATION_RUN=run_20261127_05_gpu0_resume_c33 VLN_ROUTE_ABLATION_GPU=0 .runtime/crossing_vllm27/bin/python -B scripts/run_route_ablation.py --launch
本轮根目录summary.json在GPU0评分时更新；查询最新配对进展以两路逐项正式score.json为准。gpu1目录直接指向原运行。
