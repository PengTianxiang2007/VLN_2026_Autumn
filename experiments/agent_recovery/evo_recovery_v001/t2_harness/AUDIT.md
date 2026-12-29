# T2 Harness 执行层检查 · 2026-12-19

**结论**　自建后端可以作为导航 Recovery 专用的精简版 Codex。两者共享 T2 的决策空间与工具执行代码。固定动作序列后，验证了工具数据和图片传递的一致性。尚未证明真实 API 的可用性或两个后端的任务成功率相同。

本次只检查并增加离线回放脚本。未改运行逻辑，未访问模型服务，未启动仿真或恢复已暂停评测。

## 测到了什么

1. 现有 5 项 T2 接口测试、2 项旧 RSI 测试、原版 check_modes.py 的 A/C/EC 检查均通过。真实 T2 调度器配合模拟专家和环境，验证了原队列保留、候选隔离与失效、移动顺序、交还、HTTP 503 重试以及同一会话重复调用 ID 的拒绝。没有验证真实专家缓存的逐字节一致性。
2. 用两种后端分别生成单任务运行清单并模拟进入 worker，核验加载的模型、推理强度、源码哈希、policy.json 以及执行函数。自建后端不启动 codex-peng，不调用其额度接口。仍会导入仓库内的 codex_agent.py 并检查旧实验代码快照，迁移时须带上相应 Python 源码。
3. [历史回放](audit_replay.py)读取原 T2 任务的 context.jsonl 和真实保存的 RGB。用模拟 CLI 消息和模拟 HTTP 回复重放相同的调用，两边都接入实际协议适配器。逐条检查系统指令、任务提示、工具名、参数定义、描述、调用 ID、结果、历史顺序和 JPEG 字节。工具结果取自旧记录。未要求两个模型独立生成相同决策。

| 任务与报警次序 | 模式 | 调用 | 图片传递次数 | 单次最大请求体 | 累计请求体 |
|---|---|---:|---:|---:|---:|
| 330 第 3 次 | A | 4 | 24 | 2.35 MB | 4.68 MB |
| 308 第 1 次 | C | 8 | 40 | 2.95 MB | 13.55 MB |
| 308 第 2 次 | EC，移动 13 步 | 15 | 55 | 3.76 MB | 35.04 MB |

图片按工具返回次数统计，含重复帧。大小为自建后端离线序列化的 JSON 估算，不含额外服务端输出、压缩与重试，不能用作 Codex 真实流量、token 或费用对比。

## 功能边界

| 项目 | 实现与结论 |
|---|---|
| 任务控制 | 同一 T2 提示词、原指令、M192、五个工具及 Alarm.dispatch。工具调用顺序由模型选择。无额外干预偏好。 |
| 状态与权限 | API 只注册 observe、memory、probe、move、handoff。执行层只调用注入的 dispatcher。没有文件、终端、网页和通用编程工具。原 Codex 实验也禁用了这些能力。 |
| 多轮视觉 | 每次报警新建会话，按调用 ID 传递工具反馈。图片使用 RGB 转 JPEG、质量 90。原始调用和返回保留在本会话内。 |
| 交还 | 自建版在有效交还后立即退出，Codex 适配器通常等待 turn/completed。交还后的额外文本和计费不能直接视为相同。交还后继续监督由外部 T2 控制器负责。 |
| 故障 | 无调用直接结束、错误模型、明确不匹配的 effort、未完成响应均被拒绝。自建版按 HTTP 状态重试推理，超时是单次 HTTP 读超时。Codex 按工具进展计时。两种失败后的重试条件不同。 |
| 记录 | 有 session.json、prompt.txt、context.jsonl 和帧关联。API 返回 usage 时另存用量。可复核可见交互，无法从日志还原整个服务端内部状态。 |

## 重点差异与建议

1. **参数校验有缺口。** [执行器](../../../../core/rsi_harness.py)第 30、70 行使用 strict=False，只显式检查工具名与对象类型，后续依赖业务检查。在离线模拟器中，给合法 move 追加未声明字段，仍执行了左转和前进。参数描述中的 additionalProperties=false 没有被本地完整执行。未证明原生 Codex 会拒绝同样输入。建议在产生运动前按共享工具定义校验两个后端。
2. **模型强度存在证据缺口。** [传输层](../../../../core/recovery_responses.py)第 67–69 行发现显式不匹配会拒绝。未回传 reasoning.effort 时仍继续，session.json 中的 xhigh 只代表请求设置。Codex 适配器检查 thread/start 返回值。建议给实测记录区分请求值、确认值和未确认。
3. **长会话与故障恢复。** 自建版逐轮重发全部历史，没有自动压缩、断点恢复或连续无进展检测。相同 ID 拒绝仅在同一调用会话有效。重试期间不自动重放已执行的动作，但同一语义由不同 ID 发出时不能提供跨会话去重保证。完整依赖服务支持多模态工具结果与无状态历史。
4. **配置隔离。** [LocalReader](../../../../core/evo_recovery/m192_client.py) 继承父环境，包含使用 Responses 时的 RECOVERY_API_KEY。没有发现向监督服务提交此值的逻辑。建议启动无关子进程时移除此变量。
5. **尚缺真实 API 验收。** 在单独的新运行目录，选择一个容易报警的任务，验证真实服务是否接受多图工具结果、继续返回调用、交还后专家续跑并写出评分。若比较性能，须固定相同可用模型、推理强度、指令和工具设置，按同一批任务独立计分。

## 复现

在仓库根目录、既有工作区及 T2 归档可用时运行以下命令。无需真实密钥。

```bash
source ../../../envs/activate-streamvln.sh
E=experiments/agent_recovery/evo_recovery_v001
P=experiments/agent_recovery/opennav100/run_20261212_success_only_rsi6
python -B "$E/t2_harness/test_harness.py"
PYTHONPATH="$PWD:$PWD/$P" python -B -m unittest discover -s "$P" -p test_responses_rsi.py -v
python -B "$E/run_20261219_stream_three_modes_01/check_modes.py"
python -B "$E/t2_harness/audit_replay.py"
```
