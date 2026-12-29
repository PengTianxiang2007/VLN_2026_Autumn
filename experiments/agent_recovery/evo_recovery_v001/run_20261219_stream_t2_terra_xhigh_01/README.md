# T2 · StreamVLN + gpt-6.1-terra xhigh

2026-12-19 12:28 UTC · T2 Terra xhigh 按用户要求暂停，46/100 已评分。导航、Codex 和 Qwen 子进程已挂起，父进程等待。GPU 1、2、5、7 显存保留。暂停清单在本轮输出的 pause-*.json。
2026-12-19 UTC。完整独立 OpenNav-100，比较冻结 T2 更换恢复模型及推理强度后的表现。沿用 T2 原始 policy.json 的提示词与工具，M192 在线监督和建库、报警恢复及交还后继续监督，不做 RSI。每条从仿真起点执行，不复用历史轨迹。seed 100，Qwen3.8-27B-FP8 监督 seed 2，500 步，每次 24 个外部动作，最多三次接管。GPU 1 监督，GPU 2、5、7 全模型常驻导航。原账号 codex-peng，回退禁用，按用户最新指示无 5% 暂停。启动时平台计数余 5%，可能不足。基于 85b1f9e 与工作区快照。K 为本目录，I 为 outputs 下同名目录。根目录执行如下命令。服务由本轮管理，所有 worker 结束后释放。
```bash
source ../../../envs/activate-streamvln.sh
python -Bu "$K/run.py" --freeze
python -Bu "$K/run.py" --launch
```

11:51:14 UTC 启动 tmux -L peng-vln 的 t2terra19，11:54:05 监督就绪。三份模型开始导航，#11 已评分。#116 首次报警的会话已核实 gpt-6.1-terra / xhigh，并已开始工具调用。CLI 模型列表刷新出现错误，会话仍正常建立。提示词、工具定义及任务清单与原 T2 逐字节一致。按用户要求只确认启动。

12:28 UTC 暂停，12:47 UTC 按用户要求将四张卡转给 [DeepSeek 全量评测](../run_20261219_stream_t2_deepseek_max_01/README.md)。已核对启动时间、进程归属与退出状态。46 条已评分结果保留，171、531、698 在途终止，不计为失败。暂停记录、停止清单及退出码分别保存在 pause-*.json、stop-terra.json、exit.json 中。原进程已结束。
