# T2 Recovery Harness

2026-12-19，基于 85b1f9e 及当前工作区。完成接口实现与离线验证后，另行启动了 [DeepSeek 全量评测](../run_20261219_stream_t2_deepseek_max_01/README.md)。原 Terra 进程已于 12:47 UTC 退出，资源用于同一轮 DeepSeek。

[启动入口](run.py) · [后端选择](../../../../core/evo_recovery/harness.py) · [旧多轮执行器](../../../../core/rsi_harness.py) · [Responses 传输](../../../../core/recovery_responses.py) · [冻结 T2 提示词和工具](../run_20261219_stream_three_full_01/policy.json) · [接口测试](test_harness.py)

[双后端复核报告](AUDIT.md) · [真实历史调用的离线重放](audit_replay.py)

## 执行边界

每个导航 worker 只绑定一个后端。各后端使用原版 StreamVLN + M192、相同的五个工具定义及同一个 ThreeOptions 调度器。在每次实际报警时，控制器把提示词、工具、dispatch 和 done 交给选定的后端。模型自行决定调用顺序。交还后原有监督继续，关闭 RSI。

| 工具 | 参数 | 原控制器行为 |
|---|---|---|
| observe | frames | 空数组由 M192 选择证据。指定帧时只读本任务已观测帧。返回状态、帧标签及有序 RGB |
| memory | 无 | 读取三层记忆和已执行动作 |
| probe | instruction | 当前观测下隔离试读改写，返回候选 ID 及动作，不改变主状态。最多保留两个候选 |
| move | frame, actions, expect | 每次 1–4 个 F/L/R 动作，返回新状态和逐步观测，原候选失效，之后无法放行 |
| handoff | frame, choice, evidence, target, reason | 提交 A 或当前候选 ID。按实际移动区分 C 和 EC，沿用原版的 E + C 日志编码 |

- codex 复用 codex-peng 和原生动态工具。responses 复用已有自建 Harness，直接通过 HTTPS 请求 API，每次会话独立维护历史，按调用 ID 追加工具反馈。系统指令和 JPEG 编码沿用原有实现。传输层按原规则重试短暂 HTTP 故障，重复调用 ID 在调度前拒绝。T2 成功交还后立即返回，旧 RSI 默认仍等待最终文本。没有新增接管或交还策略。
- 相同接口不保证不同服务的生成结果相同。Responses 服务需要支持多模态 function_call_output、工具选择、推理强度和已有传输层的无状态历史回传。响应须包含匹配的 model 和 completed 状态。模型或后端不自动替换。自建模式导入仓库中的工具定义，不需要 Codex 可执行文件或其登录凭据。
- 默认沿用原 T2 的 gpt-6.2-sol 和 high。OpenNav-100 名单与顺序、seed 100、监督 seed 2、每条 500 步、最多 3 次接管、每次 24 个外部动作保持不变。后端选择独立于当前 Terra 运行。未继承历史额度预暂停。

## DeepSeek

指定 --backend deepseek --model deepseek-flash --effort max。使用此前直连的官方 Chat Completions 接口，要求模型调用工具。与 Responses 共用 run_tools、系统指令及 T2 的五个实际工具。按工具调用 ID 在单个报警会话内维护图文消息，模型继续推理所需的临时字段仅随会话传递，写日志时只保留公开文本、工具交互与用量。思考强度为请求值，接口不一定回显。密钥由 --key-stdin 读取一行或使用 RECOVERY_API_KEY，worker 通过匿名管道接收，正常调用无需 Codex 账号和中转。独立实测前完成模拟多轮协议检查，以及一次无任务数据的线上观察、图像辨色和交还测试。

## 启动

在项目根目录使用现有环境。以下自建模式示例读取环境中的完整 API 地址和密钥，不从个人 Codex 登录或旧中转配置提取凭据。请使用私有环境变量注入密钥，勿将密钥置于命令行参数或仓库。端点示例格式为 https://example.invalid/v1/responses，需替换为实际服务。选择可用 GPU，导航与监督分卡。每次使用新的运行编号。

```bash
source ../../../envs/activate-streamvln.sh
H=experiments/agent_recovery/evo_recovery_v001/t2_harness
python -B "$H/test_harness.py"

# 自建后端。以下检查只确认变量非空。
: "${RECOVERY_RESPONSES_ENDPOINT:?Set a full HTTPS Responses URL}"
: "${RECOVERY_API_KEY:?Set the API key privately}"
export RECOVERY_RESPONSES_ENDPOINT RECOVERY_API_KEY
python -Bu "$H/run.py" --backend responses --model gpt-6.1-terra --effort xhigh \
  --run-id terra_api_01 --gpus 2 5 7 --supervisor-gpu 1

# 独立对照轮。此前一轮结束并释放设备后再运行。
python -Bu "$H/run.py" --backend codex --model gpt-6.1-terra --effort xhigh \
  --run-id terra_codex_01 --gpus 2 5 7 --supervisor-gpu 1
```

两条评测命令可单独执行。省略 --ids 即跑 100 条。只做少量真实验证时可加 --ids 308 并设 --gpus 2。单条不保证触发报警。Responses 模式会把本轮提示、所选 RGB 和工具反馈发给所配置的服务。

运行目录为 outputs/agent_recovery/evo_recovery_v001/t2_harness/运行编号。launch.json 保存模型、后端、参数、代码摘要与端点指纹，policy.json 逐字节复制 T2 协议。每条轨迹的 alarm-*/try-* 下保存 prompt.txt、session.json、context.jsonl。图片通过帧标签关联本条轨迹的 rgb 目录。Responses 返回用量时另写 usage.jsonl。日志保留模型公开输出、参数、反馈和错误，不记录私有推理或授权请求头。每条结果和 scored.json 保持原格式，整轮退出状态见 exit.json。

## 验证

2026-12-19，StreamVLN 环境下 [5 项离线测试](test_harness.py) 与原 [2 项 RSI 回归测试](../../opennav100/run_20261212_success_only_rsi6/test_responses_rsi.py) 全部通过。模拟 HTTP 回复与机器人、专家实例，调用真实 T2 报警调度和 Responses 编码。覆盖 A/C/EC、历史图片与动作反馈、错误指令、移动后旧候选失效、重试与重复调用、交还终止、后端选择和冻结清单。以上是 Responses 后端的离线测试，不含 DeepSeek 实测。新增 DeepSeek 图文与交还测试后共通过 6 项接口及 2 项旧 RSI 检查。
