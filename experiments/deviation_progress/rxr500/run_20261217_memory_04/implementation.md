### 11.1 本地运行

以下示例在项目根目录执行。需要有本地常驻 Qwen3.8-27B-FP8 的 vLLM 服务，模型别名 `route53-qwen27b`，使用本项目的对话模板。输入文件是 JSON。相对图像路径按照该 JSON 所在的目录解释。举例的 `frames/` 中有 `0000.png` 至 `0011.png`。最后一个动作 0 只提出拟停。输入中不填写距离、坐标、终局标签、场景或任务编号。

```json
{
  "capture": "frames",
  "instruction": "Walk down the hall. Stop by the cabinet.",
  "actions": [1,1,1,1,1,1,1,1,1,1,1,0]
}
```

```bash
python3 scripts/run_memory_supervision.py recording.json \
  --version METHOD_ID --expert asena --budget 500 --check-inputs

python3 scripts/run_memory_supervision.py recording.json \
  --version METHOD_ID --expert asena --budget 500 \
  --port "$QWEN_PORT" --out outputs/my_supervision_run
```

端口变量在运行前指向本机服务。执行预算要传该任务的实际预算上限。上面的 500 只是命令示例，不能按已知最终长度为每条轨迹定制。输出目录需为尚不存在的目录。可以改用 `--expert streamvln`，专家名称作为记录元数据，两者的监督规则一致。默认版本仍为 M13-simple，调用新方法时显式指定。该入口不会自行启动导航、训练或模拟器。

主服务使用一张设备名为 NVIDIA GeForce RTX 4090 的显卡，系统报告可用总显存 49,140 MiB，权重 Qwen3.8-27B-FP8 全程常驻，未使用 CPU 卸载。本地记录的版本为 Python 3.12.12、vLLM 0.19.1、xgrammar 0.2.9、PyTorch 2.10.0、Transformers 5.8.1。上下文上限 16,384 个词元，每次最多 8 张图，每图预处理上限为 307,200 像素。批量复测服务允许 14 条并发序列，串行计时只发一条。冻结记录含模板和模型配置文件的摘要。权重并未打包，摘要也未覆盖全部分片。

M192 的后续途中请求使用推理环境已经安装的 `xgrammar`，从相同 JSON Schema 生成限制字段间空格的语法。初次结构化输入和局部距离审核仍用 vLLM 默认的 JSON 约束。客户端需要有相应库。

每个问题先给文本，随后对每张图按升序给一段 `Frame t` 文本和对应 PNG。结构化请求的用户文本按字段顺序序列化为 JSON 字符串。采样温度 0、种子 2、关闭思考输出，结构化回答上限 512 个生成词元。对分类题只允许一个词元，M192 使用本地分词器中 A 至 D 的 32 至 35。二元对照使用 Yes、No 的 9175、2665。请求中可以保留诊断性的词元概率，新方法没有根据概率进行打分或改变报警阈值。换权重、分词器或推理服务时需核对这些假设。

- 首问字段依次为 `instruction, start, end, proposed_stop, executed, words`。末项形如 `1:Walk 2:down 3:the 4:hall.`，包括原始指令的全部词。
- 已有记忆的途中请求字段依次为 `instruction, start, end, executed, goals, prior`，其中 `prior` 按 `last_fact, latest_fork, proof` 排列。历史对照 M181 和 M189 还在 `instruction` 后插入 `completed`。
- 已有监督记录后的拟停统一使用阶段问题 `Navigation instruction: {原始指令}`。这里的花括号是说明用的占位符。M192 不根据上一轮的路线结论另写问题。
- 阶段 A 的局部请求字段依次为 `instruction, start, current, executed`。该处的 start 是接近过程的起始帧，和写回本次时间记录的区间起点可能不同。

### 11.2 输出和源码

| 位置 | 内容 |
|---|---|
| `requests.jsonl` | 每个检查点一行。普通拟停的 `parts` 依次保存原始问题和答复，不能用行数代替 HTTP 请求数 |
| `decisions.jsonl` | 逐次判定、帧号、事实描述、有效证明、分支更新和报警。与研究批处理目录的布局不同 |
| `first_alarm_context.json` | 仅在出现首报时写出。保存当时的历史，不含后续推理 |
| `result.json` | 版本、专家、首报、最后的任务内记忆和耗时。若使用 `--until-first`，这里记录的是首报时状态 |
| `core/evo_recovery/simple.py` | 动作时序和全前缀取图。文件中的轻量版分差用于对照 |
| `core/evo_recovery/structured.py` | 初次提问、原文切分、证据约束、更新三类记忆和连续冲突确认 |
| `core/evo_recovery/route_review_interval.py` | 当前读回、途中问题、拟停分流、记录实际请求和监督不到的尾段 |
| `core/evo_recovery/route_review.py` | 对照所用的最后转弯和拟停视图。M192 的普通拟停直接按全前缀采样 |
| `core/evo_recovery/route_review_stop.py` | 接近窗口、末段四类评估和 JSON 格式 |
| `core/evo_recovery/structured_replay.py` | 实际服务请求、版本入口、日志和输出 |
| `experiments/deviation_progress/rxr500/run_20261217_memory_04/` | 开发试验记录、清单、选版理由、冻结指纹和配对统计。其中大量探索分支均不被当前部署入口导入 |

无法解析的模型响应或传输错误属于技术中断。试验回放保留失败记录，并对相同输入核对已完成的前缀，避免把未完成的问题算成通过。具体中断和补发见实验记录。正式离线入口遇到这类问题会报告错误，调用方需要保留日志。模型按每一条录制独立初始化任务记忆。没有把同一任务的专家 A 的答复拿给专家 B 作为经验。
