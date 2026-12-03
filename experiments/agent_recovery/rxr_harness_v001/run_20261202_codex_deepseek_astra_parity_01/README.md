# Astra 与 DeepSeek 的 Codex 配置核对 · 五例重跑前检查

2026-12-02。要求在仅更换底层模型的条件下重跑 R383、R393、R109、R311、R165。本次只完成会话、文件和官方接口检查。正式导航未启动，未分配 GPU。当前方法与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

## 实际会话和输入

依据每例原 Astra 评分对应的 attempt 和上一轮 DeepSeek 的 thread.started 记录，匹配双方 Codex rollout。每组五例结果一致。

| 项目 | 历史 Astra medium | 上一轮 Codex + DeepSeek Flash |
|---|---|---|
| Codex CLI 版本、推理力度、沙箱、审批 | 0.172.0，medium，只读，never | 相同。DeepSeek 用户配置默认力度为 max，实际会话被命令行指定为 medium |
| 模型目录配置与实际工具 | code_mode_only，启用 code_mode_host。首个调用为 custom_tool_call exec | 用户配置和启动参数都关闭 code_mode_host。首个调用为 mcp__rxr 的 observe |
| 基础指令 SHA256 前十位 | b311e82e86 | cbefa6b0be |
| 实际有效上下文窗口，tokens | 258400 | 996147 |
| 配置加载与网络路径 | 忽略用户配置，OpenAI 登录，使用用户的 7892 代理 | 加载指定 DeepSeek 用户配置，官方 DeepSeek 直连 |
| Codex 工作目录 | 各例实际使用的冻结源码目录 | RxR 工作树根目录 |
| Habitat CPU 绑定槽位，依次按上述 case 排序 | 40、41、10、45、16 | 0、1、2、3、4 |

双方的原始导航 prompt、有效节点 JSON、报警帧、接管位姿与首张 PNG 均逐例相同。病例计划的差异仅为 model 和 cpu_pair，seed 都是 100，移动预算都是 300。比较实际运行目录中的三个 RxR 脚本（接管、环境创建和恢复控制器）及机器人 MCP，五例各自的四个源码文件均与上一轮 DeepSeek 保存的快照字节一致。差异来自同一启动代码内针对模型选择的分支，以及 Codex 模型目录的配置。

## DeepSeek 官方接口的实测

向用户指定登录配置指向的 https://api.deepseek.com/responses 发送最小测试。模型 deepseek-flash，reasoning.effort 为 medium，输入仅要求调用 exec 输出数字 1。

| 工具声明 | HTTP | 服务端结果 | Request ID |
|---|---:|---|---|
| 自由文本 custom 工具 exec | 400 | Unsupported custom tool: 'exec'. Only 'apply_patch' is supported. | 26cc9ffd-f4d9-40d1-b330-bdf82eb6d169 |
| functions 命名空间内的 custom exec | 400 | 拒绝在命名空间内声明 custom 工具 | 13560ff7-b45e-4067-874f-a3413dbbae69 |

服务端在工具参数校验阶段拒绝请求。将 exec 改为 function 工具或改名会改变模型看到的工具协议，不能作为“只换模型”的五例复验。官方接口新增对任意名称 custom 工具的支持后，可按同一声明复查。[DeepSeek Responses API 工具支持](https://api-docs.deepseek.com/guides/responses_api/) · [上一轮五例的输入和源码清单](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_highspl5_01/manifest.json)
