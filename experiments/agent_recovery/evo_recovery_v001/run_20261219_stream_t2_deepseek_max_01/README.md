# StreamVLN T2 · DeepSeek Flash max

2026-12-19 UTC，85b1f9e 与工作区快照。用户指定使用 DeepSeek 运行一轮。沿用[此前自建 Harness 的 DeepSeek 设置](../../rxr_harness_v001/run_20261203_direct_deepseek_max20_01/README.md)，通过 [T2 Harness](../t2_harness/README.md) 直接调用 DeepSeek Chat Completions，指定 deepseek-flash 和 max，启用思考。复用原 T2 的系统指令、工具、提示词与评测协议。全部 OpenNav-100 从原始起点运行，seed 100，M192 监督 seed 2，交还后继续监督，500 步，每次 24 个外部动作，每条最多 3 次接管，无 RSI。独立运行，已暂停的 Terra 模型保留。使用 GPU 3 运行 Qwen3.8-27B-FP8，GPU 0、4、6 各常驻一份 StreamVLN。

在项目根目录激活 ../../../envs/activate-streamvln.sh 后，凭据由私有管道传入。只允许向 DeepSeek 官方接口发送本轮输入，密钥不进入命令行、实验日志或仓库。输出位于 outputs/agent_recovery/evo_recovery_v001/t2_harness/run_20261219_stream_t2_deepseek_max_01。运行命令如下。

```bash
python -Bu experiments/agent_recovery/evo_recovery_v001/t2_harness/run.py --backend deepseek --model deepseek-flash --effort max --run-id run_20261219_stream_t2_deepseek_max_01 --gpus 0 4 6 --supervisor-gpu 3 --key-stdin
```

12:36:20 UTC，独立 tmux 会话 t2ds19 启动 [start.sh](start.sh)，密钥经一次性私有管道传递，取用后管道已移除。[check.py](check.py) 使用合成色块和测试指令，两次真实模型请求完成 observe、辨色与 handoff。12:36:28 冻结 100 条任务并启动本轮。已核对 [policy.json](policy.json) 和 [episodes.txt](episodes.txt) 与 T2 逐字节一致。完整配置见 [launch.json](launch.json)。[适配器](../../../../core/evo_recovery/harness.py) 使用 DeepSeek 官方 Chat Completions，复用旧版工具请求与多轮上下文管理，工具选择为 required。max 为请求参数，仅当服务返回相应字段时才记录实际回显值。原 Responses 模式测试、旧 RSI 验证和历史回放均通过。

12:44 UTC，三名导航 worker 和监督服务运行正常。任务 166 在第 51 步完成两次试读，选择 P2，以模式 C 零移动交还。专家随后继续执行，第 69 步收到新监督结果。任务 70 在第 90 步开始接管，已执行 24 个外部动作。工具拒绝了超出取图范围和剩余动作预算的请求，模型收到反馈后继续调用。上述检查验证了真实工具调用及交还后的监督，任务成功率须等整轮评分。

## 追加四张卡

12:47 UTC 原 Terra 轮退出，12:48 UTC 使用 [expand.sh](expand.sh) 和 [expand.py](expand.py) 启动第二组，tmux 会话 t2ds19extra。首次直接重定向启动在创建 extra 之前退出，没有领取任务。重试使用原版私有管道入口。GPU 1 部署和 GPU 3 相同的监督模型与推理参数，GPU 2、5、7 各运行一份 StreamVLN，使用原 Harness 的 worker 和相同的 DeepSeek 配置。原三份专家继续运行。两组共用同一份 100 条清单、episodes、locks、policy.json。新增进程只领取尚未创建任务锁的路线。涉及异步监督，并行程度变化可能影响触发时刻。

补充启动配置、GPU 状态及监督日志在主输出的 extra/。两组专家退出后，各自的监督进程自动关闭。根目录及 extra 下的 exit.json 仅记录本组退出瞬间的累计评分数。若原组先结束，旧入口可能提示 Incomplete run。以两组完成后的 combined.json 为准，核对每条结果的任务 ID、进程、任务锁与两组退出码。进度统计只遍历根目录 episodes 一次。

两组启动后分别运行 [check_release.py](check_release.py) 等待各自三份 StreamVLN 退出。检查程序仅持有本组已核对的进程句柄，不占用 GPU。监督服务由启动器正常回收。若三份专家全部退出后服务仍滞留超过 90 秒，检查程序仅清理本组的原始服务进程。退出后用 nvidia-smi 核对，结果分别写入 release.json 和 extra/release.json。

12:51 UTC，第二组监督服务就绪。GPU 7、2、5 分别领取 403、513、643，已核对六份 StreamVLN 进程领取的路线上没有重复、任务锁与 PID 一致。已核对两组 launch.json 之间仅有部署位置、时间和扩展校验值差异。

13:45:40 UTC，按用户要求暂停并保留 8 张卡显存，准备切换至 [福利分组1 · Sol 自建 Harness](../run_20261219_stream_t2_codebot_sol_high_01/README.md)。76 条已评分，40、576、1284、1056、232、13 在途。18 个导航、读取和监督相关进程均确认处于暂停状态，进程启动时间记录于本轮输出下的 pause-*.json。

13:51 UTC，Codebot 协议复测通过后按要求切换，停止本轮。76 条评分保留，6 条在途任务中止。两组 release.json 均确认旧进程显存已释放。后续 [福利分组1 · Sol 自建 Harness](../run_20261219_stream_t2_codebot_sol_high_01/README.md) 从独立队列重新开始，不合并两轮数据。
