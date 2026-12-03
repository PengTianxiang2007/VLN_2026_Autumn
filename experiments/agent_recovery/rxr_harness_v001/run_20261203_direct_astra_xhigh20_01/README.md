# 自建恢复 harness · GPT-6.2 Astra xhigh · 同批 20 例

使用自建 Tool v2 recovery harness，通过用户指定的 `https://cf.api.fan/v1/responses` 调用 `gpt-6.2-astra`。思考强度选择 `xhigh`，与 Codex + Astra xhigh 对照。提交前以同一协议验证了两轮交互，包括首轮调用工具、第二轮识别工具返回的测试图像，并核实接口回传模型和档位。

完整复用自建 DeepSeek 20 例实验的 case 顺序、首次报警实测位姿、prompt、历史 RGB、有效节点及原版评分。Habitat seed 100，全程恢复，300 个移动或转向动作，自主 STOP。每个 episode 独立上下文。自建 harness 使用 Responses 的函数调用和图像输出格式，保留之前的指令、观测、函数调用和回执。每轮记录实际接口耗时、确认的模型和 usage。GPU 1 上同时最多 10 个本实验 worker，技术中断独立重试一次，逐 episode 与同 seed 原版配对。

启动命令为 `python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_direct_astra_xhigh20_01/run.py submit`。端点密钥由仓库内的私有本地配置读取，模式 0600。[冻结清单及源码哈希](selection.json) · [运行状态及配对成绩](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_direct_astra_xhigh20_01/status.json)。

已评分 20/20，技术跳过 0。 Astra SR 19/20（95.00%），平均 SPL 0.6031。 原版 SR 8/20（40.00%），平均 SPL 0.3311。
