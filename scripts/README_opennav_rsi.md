# OpenNav100 自建 Harness 与 Codex 对照

从仓库根目录使用 ASENA 环境。以下命令只核验 ASENA 基线、记忆版本链和文件摘要，不访问服务或申请 GPU。

```bash
source ../../../envs/activate-asenavln.sh
BANK=outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/banks/W6
python -B scripts/run_opennav_rsi.py --run-id terra_w6_01 --bank "$BANK" --check
```

正式运行需要两路已启动的 route53-qwen27b 监督服务。将其完整的 chat/completions 地址分别放入 QWEN0、QWEN1。若省略 --qwen-endpoints，沿用原实验的两路地址。启动时会先检查模型列表。导航模型由两个常驻 GPU worker 复用。运行前确认本人的 GPU 资源和服务可用。

自建后端从环境读取 RECOVERY_API_KEY、RECOVERY_RESPONSES_ENDPOINT。使用完整 HTTPS Responses 地址，密钥只通过 Bearer 请求头传入。沿用仓库直连模式，要求非流式 JSON、图像工具结果、加密推理项回传和 gpt-6.1-terra high。自建后端的接管和可选复盘均使用 default 服务档位，记录在 harness.json 中。多轮还需 gpt-6.3-astra xhigh。

```bash
python -B scripts/run_opennav_rsi.py --harness responses --run-id terra_w6_01 \
  --bank "$BANK" --rounds 1 --qwen-endpoints "$QWEN0" "$QWEN1"
```

对照运行使用 --harness codex 和新的 --run-id，例如 codex_w6_01。该路径仍使用原 Codex 启动器。两种后端共用 RSI v2 的提示词、工具定义、记忆注入、技能、交还和成功标签复盘。自建端将动态工具的 inputSchema 映射为 Responses parameters，按 call_id 回传文字与图片，保留完整会话，收到终止工具后的最终回复再结束。没有实现 Codex 内部上下文压缩。

--rounds 表示从指定版本起执行的轮数。W6 加一轮只执行 round_7，完成后不生成 W7。加两轮时，在第七轮评分后复盘生成 W7，供第八轮使用。不传 --bank 从 W0 开始。Sol 六轮实验最后可用的记忆为 W5。

结果保存在 outputs/agent_recovery/opennav100/harness_<run-id>/。相同配置和编号可续跑。更换模型后端或起始记忆需另取编号。只向独立输出目录复制记忆文件与版本信息，每个任务再使用私有副本。源记忆及历史成绩保持原样。

离线测试在激活上述环境后执行。

```bash
cd experiments/agent_recovery/opennav100/run_20261212_success_only_rsi6
python -B -m unittest test_responses_rsi test_recovery_memory test_success_only
```
