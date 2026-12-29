# EvoRecoveryNav v001 · 冻结专家的单任务恢复

2026-12-22 · [StreamVLN 第一层 RSI，OpenNav 开发集 50 条](run_20261222_rsi50_01/README.md) 已启动。固定 50 条，G0 至 G4 各跑一轮。Codebot Sol high 在线恢复，个人 Codex Astra xhigh 整轮复盘并更新 R1–R5。进展按输出 status.json 与各代 scored.json 汇总。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](run_20261221_async20_success_01/README.md) 预选原版成功 20 条，全部再次成功。扣除 STOP 相关等待，平均途中等待 9.92 秒，增幅 46.05%。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](run_20261221_async40_01/README.md) 40 条计划已取消，未进入评测。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](run_20261221_async10_01/README.md) OpenNav-100 前 10 条已完成。原版与异步版均为 3/10（30%），平均 SPL 0.260090。49 个普通窗口均与移动重叠，43 次等到下一检查点。

2026-12-20 19:49 UTC · [方法详解](http://134.175.18.101/vln/evorecoverynav_method_20261220_01/EvoRecoveryNav_Method_20261220.md) 源文件 docs/EvoRecoveryNav_Method_20261220.md，SHA256 7d8b51033c84eef5482de4e680e6402da05f96cafea1479455b4b7deeeebd598。远端与公网全文验证通过。完整说明版与 AT 说明版均停止于 110/165，配对共同任务 140 条。

2026-12-20 18:15 UTC · [Spatial-AT + MemoryBank 说明版](run_20261220_at_manual/README.md) 两组并行，OpenNav-100 与扩展 200。上一轮完整说明版按要求停止于 165 条。

2026-12-20 15:56 UTC · [memorybank说明版](run_20261220_memory_manual/README.md) 已排队，OpenNav-100 加上一轮扩展集前 200 条。只修改 memory 和 observe 工具说明。

2026-12-20 12:10 UTC · [空间记忆仅保留 at](run_20261220_memory300/README.md) 已与进度消融并行启动，进度组完成后自动扩容。普通分组2，OpenNav-100 全量。

2026-12-20 · [T2 三层记忆消融与新增 300 条评测](run_20261220_memory300/README.md) 已更新，福利分组2 严格时间消融运行中，已排队空间、进度消融及两条完整对照。普通分组2 继续跑扩展集。

2026-12-19 · [福利分组2](run_20261219_stream_t2_sol_benefit2/README.md)、[普通分组2](run_20261219_stream_t2_sol_normal2/README.md) 已排队，普通分组1 释放后并行各跑 100 条。

2026-12-19 15:14 UTC · [普通分组1 · 第二轮换密钥续跑 02b](run_20261219_stream_t2_codebot_sol_high_02b/README.md) 保留 4 条原评分，使用新密钥运行剩余 96 条。统计从 02b 主目录读取，分开说明换密钥前后来源。

2026-12-19 14:53 UTC · [普通分组1 · 自建 Harness + Codebot Sol high 第二轮前段](run_20261219_stream_t2_codebot_sol_high_02/README.md) 已启动独立 OpenNav-100 测试。GPU 1、5 监督，0、2、3、4、6、7 导航。上一轮 98 条已评分，190、1071 因中转 503 中断，不合并成绩。

2026-12-19 13:52 UTC · [福利分组1 · 自建 Harness + Codebot Sol high](run_20261219_stream_t2_codebot_sol_high_01/README.md) 图像工具与交还调用已通过，已启动 OpenNav-100 全新一轮。GPU 1、3 监督，0、2、4、5、6、7 导航。DeepSeek 已终止，保留 76 条正式评分。

2026-12-19 13:45 UTC · [福利分组1 · 自建 Harness + Codebot Sol high](run_20261219_stream_t2_codebot_sol_high_01/README.md) 准备从零重跑 OpenNav-100。中转账户返回余额不足，未启动。DeepSeek 已暂停，76 条已评分，6 条在途，8 张卡保留显存。

2026-12-19 · [T2 自建 Harness 直连 DeepSeek Flash max](run_20261219_stream_t2_deepseek_max_01/README.md) OpenNav-100 单轮评测。12:47 UTC 终止原 Terra 轮，保留 46 条有效结果。12:48 UTC 启动第二组，监督 GPU 1、3，导航 GPU 0、2、4、5、6、7。共用任务队列，结束后释放全部模型。两组汇总见本轮输出的 combined.json。

2026-12-19 12:28 UTC · T2 Terra xhigh 按用户要求暂停，46/100 已评分。导航、Codex 和 Qwen 子进程已挂起，父进程等待。GPU 1、2、5、7 显存保留。暂停清单在本轮输出的 pause-*.json。

2026-12-19 · [T2 双后端 Harness](t2_harness/README.md) 已接入自建 Responses 执行器，保留 Codex 后端与相同工具。5 项接口测试和 2 项旧 RSI 测试通过。尚未发起新线上评测。

2026-12-19 · [T2 Terra xhigh 全量轮](run_20261219_stream_t2_terra_xhigh_01/README.md) 已启动。冻结 StreamVLN T2 配置，更换 Recovery 为 gpt-6.1-terra xhigh，100 条从头执行。

2026-12-19 11:40 UTC · 按用户要求停止 T3-auto（39/100）及取消单次上限重跑（5/11）。两轮已释放，保留部分结果，不自动恢复。

2026-12-19 · [T3-auto 已接管 11 条重跑](run_20261219_stream_shared_retake_01/README.md) 已启动。从头执行，取消单次物理接管上限，保留 500 步总预算。独立于原全量轮。

2026-12-19 · [后续 Codex 接管配置](run_20261219_stream_shared_budget_01/README.md) 已取消单次 24 步限制，沿用任务总预算。未启动新轮，当前 T3-auto 配置不变。

2026-12-19 · [StreamVLN T3-auto](run_20261219_stream_t3_auto_01/README.md) 已启动 OpenNav-100 独立全量轮。A/C/EC 自主选择，物理纠偏时优先回到误选分叉并进入正确支路。个人账号，本轮不预留额度。按用户要求仅核实启动，未安排后续跟踪。

2026-12-19 · [T2 接管回放 36 条](run_20261219_stream_three_full_01/exports/recovery_replay_01/README.md) 已发布[同步回放](http://134.175.18.101/vln/evorecoverynav_streamvln_t2_replay36_20261219_01/index.html)和[离线包](http://134.175.18.101/vln/evorecoverynav_streamvln_t2_replay36_20261219_01/StreamVLN_T2_Recovery_36.zip)。27 条仅改写，9 条含物理纠偏，排除全程放行。两版 72 条轨迹的成败与 SPL 已校验。

2026-12-19 · [StreamVLN 三选项 T2](run_20261219_stream_three_full_01/README.md) 完成独立 OpenNav-100 全程评测。原版 52/100（52%，SPL 0.4558），V2 为 69/100（69%，0.5492），直接接管 62/100（62%，0.4872），T2 为 67/100（67%，0.5297）。T2 报警 51 条，救回 16 条、误伤 1 条。与 V2 比少成功 2 条，外部动作从 622 步降至 163 步。[开发迭代](run_20261219_stream_three_tune_01/README.md)共 42 次，覆盖 17 个难例。三个专家与共享 Qwen 均已释放。[结果与下载](http://134.175.18.101/vln/evorecoverynav_streamvln_three_modes_opennav100_20261219_01/index.html)

2026-12-19 · [StreamVLN 直接接管对照](run_20261219_stream_direct_opennav100_01/README.md) 已完成。原版 52/100（52%，SPL 0.4558），V2 69/100（69%，0.5492），直接接管 62/100（62%，0.4872），相对原版救回 14 条、误伤 4 条。 [逐条结果](http://134.175.18.101/vln/evorecoverynav_streamvln_direct_opennav100_20261219_01/index.html)

2026-12-19 · [ASENA-VLN-4B + M192 + Codex V2 全量配对评测](run_20261219_asena_sol_opennav100_01/README.md) 已完成。原版 76/100（76%，SPL 0.7063），V2 82/100（82%，SPL 0.7207）。救回 8 条，误伤 2 条。原留出 50 条从 37/50（74%，0.6716）升至 40/50（80%，0.6989）。 ASENA 模型全部退出。[逐例结果](http://134.175.18.101/vln/evorecoverynav_asena_opennav100_v2_20261219_01/index.html)

2026-12-18 · [StreamVLN + M192 + Codex V2 全量在线单轮](./run_20261218_sol_opennav100_01/README.md) 已完成并释放模型。原版 R2 为 52/100（52%，SPL 0.4558），V2 为 69/100（69%，0.5492），救回 18、误伤 1。原留出 50 条从 28/50（56%，0.5080）增至 35/50（70%，0.5820）。冻结、无 RSI。[逐例结果](http://134.175.18.101/vln/evorecoverynav_streamvln_opennav100_v2_20261218_01/index.html)

2026-12-18 · [原版 StreamVLN 补跑两轮已完成](run_20261218_native_repeat_01/README.md)。两轮均为 52/100、SPL 0.4558。50 条开发任务中 26 条三轮至少失败两次，分为 8 条初筛、9 条扩展、9 条同场景不同路径专项测验，[Codex V2 开发难例初筛 5/8、扩展 3/9，合计 8/17（47.1%，SPL 0.2492）](run_20261218_sol_filtered_01/README.md)。另外 50 条不参与迭代。[旧初筛](run_20261218_m192_sol_high_01/README.md) 已中止，已评分 3 条不纳入新一轮。

2026-12-18 · [H15 开发分支组合](run_20261218_m192_01/one_edit/README.md) 原版 63/100（63%），SPL 0.5723；H9 在线 69/100（69%），SPL 0.5976；H15 离线组合 74/100（74%），SPL 0.6230。未做独立在线验证。

2026-12-18 · [M192 在线恢复与冻结专家交还](run_20261218_m192_01/README.md) 07:42 暂停，随后恢复开发。H9 在开发区 50 个任务 × 双专家中，原版 63/100（63%，平均 SPL 0.572275），恢复后 69/100（69%，平均 SPL 0.597599），救回 7、误伤 1。未启动恢复留出评测。

2026-12-16。基于 85b1f9e 及工作区中已有的 ASENA、StreamVLN 适配。本版保留原导航权重和原生控制器。所有记忆在新任务开始时清空。没有 RSI、跨轮复盘、按任务 ID 检索或 W7 注入。每个 worker 只加载一次完整专家模型，执行期间常驻 GPU。

[实现目录](../../../core/evo_recovery/) · [运行入口](../../../scripts/run_evo_recovery.py) · [离线报告](../../../scripts/report_evo_recovery.py) · [短前缀隔离验证](run_20261216_adapters_01/README.md)

## 运行

从仓库根目录执行。下例 GPU 号为示例，须先按共享服务器规则确认可用。每次运行给出新的输出路径。默认使用 OpenNav100、seed 100、500 个 Habitat 动作，前进、转向和已提交的 STOP 都占预算。外部每次最多移动 24 步，全局至多接管 3 次。参数为 `--budget`、`--max-moves`、`--max-interventions`。这是初始工程配置，尚未用导航结果选参。

```bash
source ../../../envs/activate-asenavln.sh
python -B scripts/run_evo_recovery.py --expert asenavln --ids 469 --check
python -B scripts/run_evo_recovery.py --expert streamvln --ids 469 --check
```

`--check` 只导入适配、读取清单并检查场景和 navmesh，不加载权重。运行器按专家选择环境，也支持 `--benchmark r2r` 和 `--benchmark rxr` 的 val_unseen。任务 ID 必须显式指定，多个 ID 用空格分隔。原生 StreamVLN 加载器沿用仓库 RxR 的资源布局。使用本机已有配置时，需要保留 RxR 数据链接和 SigLIP 权重。

### 运行裸专家及在线恢复

```bash
RUN=outputs/agent_recovery/evo_recovery_v001
python -B scripts/run_evo_recovery.py --expert asenavln --ids 469 --mode native \
  --gpu 0 --output "$RUN/native_01"
python -B scripts/run_evo_recovery.py --expert asenavln --ids 469 --mode online \
  --gpu 0 --qwen-gpu 1 --local-only --output "$RUN/local_01"
python -B scripts/report_evo_recovery.py "$RUN/local_01" --baseline "$RUN/native_01" \
  --output "$RUN/local_01_report"
```

- `native` 直接执行原专家提案，关闭监督、试读与恢复。
- `online` 单轨执行，允许重复接管。Qwen 负责指令分段、窗口选点、去重、事实与进度核验。默认由 Responses 模型负责当前复核、改写、独立核查、试读选择及物理恢复。使用该配置时去掉 `--local-only`，从环境读取 `RECOVERY_RESPONSES_ENDPOINT` 及 `RECOVERY_API_KEY`，会将所选画面与指令等提交至该服务。默认模型 gpt-6.1-terra，high，default 服务档位，支持 `--strong-model`。每次调用使用新上下文，外部动作由本地控制器校验和提交。
- `--local-only` 的复核和恢复也使用指定的 Qwen 服务，不调用 Responses。与两模型配置分开记录。
- `--qwen-gpu` 使用本机 `.runtime/rxr-online/qwen.env` 与已有对话模板启动独立的 Qwen3.8-27B-FP8 服务，结束时关闭本次服务。也可省略该参数，用 `EVO_QWEN_ENDPOINT` 指定已有的完整 vLLM chat/completions 地址，可选 `EVO_QWEN_KEY`。端点需支持多图、structured_outputs 和 JSON 对象。默认服务名 route53-qwen27b。已有服务由原启动方管理。

### 开发期同前缀配对

```bash
python -B scripts/run_evo_recovery.py --expert asenavln --ids 469 --mode pairs \
  --at 4 --branches BCDEFU --gpu 0 --qwen-gpu 1 --local-only --output "$RUN/pairs_01"
python -B scripts/report_evo_recovery.py "$RUN/pairs_01" --judge local \
  --qwen-gpu 1 --output "$RUN/pairs_01_judged"
```

`--at` 按初始观测为 0 的全局动作边界编号，允许抽取未报警片段。示例只说明用法。开发时从未用于最终测试的场景取样，保留历史依赖、简单转向、拟 STOP、自纠与随机正常片段。OpenNav100 已用于开发诊断。

A 在共同前缀结束时锁定原指令要求、通过与失败判据和候选输入，随后放行。其他分支从同一初始状态、seed 和原生策略重放，通过全部前缀 RGB、实际动作、当前原生提案和剩余预算的摘要比对后，复用锁定问题。候选看不到 A 的后续动作和评分。每个分支只在该点干预一次，之后独立续走至结束，不再接管。原生 STOP 发生在指定帧之前或重放不一致会报错，禁止拼接。无可用候选时在 branches.json 单列原因。该能力仅供开发对照。

| 代号 | 操作 | 可用条件 |
|---|---|---|
| A | 保持当前队列、缓存与指令 | 默认对照 |
| B | 同指令原地重启 | 两个专家 |
| C | 当前帧与剩余指令重启 | 改写通过独立上下文核查 |
| D | C 加必要的真实历史 | ASENA，历史证据核查通过 |
| E | 真实转向或沿已知路径返回，每步重查，再选择可用的重启方案 | 有可核查的物理操作且预算允许 |
| F | 同指令完整历史重新推理 | ASENA 原生决策边界，仅开发对照 |
| U | C 加与 D 同数量的均匀历史帧 | ASENA，需有 D，仅开发对照 |

F 保留视觉历史，控制器状态会重新初始化。StreamVLN 的多模态历史依赖同步的深度、相机参数、位姿与时间，v001 没有为 D/F/U 构造替代历史。两位专家的输入尺度和传感器沿用各自配置。切勿将同一个任务在两位专家上的自然经历当作同一物理前缀。

## 在线控制与观测边界

1. [任务记忆](../../../core/evo_recovery/memory.py)完整保存每条实际观测，按原文顺序登记子任务、访问、支持和反证。前驱条件重新打开时同步撤回依赖进度。缩略 RGB 相似度仅用于提名可能的再访和去除冗余帧，地点合并需要可核实的旧图和当前图。没有精确的全局坐标推断。
2. [监督器](../../../core/evo_recovery/monitor.py)按序异步审核，窗口最多六帧，转向结束、疑似停滞和拟 STOP 可提前结束窗口。只保留去重后的有效节点。语义判断对应窗口末帧，避免把依赖后续画面的结论提前算到候选帧。监督判断、到达和生效帧分别记录。拟 STOP 在实际提交前等待审核，提交后结束。接管次数用尽后保留审核记录，遵循原生动作。
3. [决策](../../../core/evo_recovery/control.py)只接收原指令、已发生的记录、前视 RGB 和原生提案。默认单次视觉请求上限 8 帧。复核与起草候选时，各可申请一次回查，最多 4 个已观测帧。可用 `--sampling uniform` 改变基础取帧策略。专家保留原生传感器，外挂无法读取仿真位姿、参考路线、目标距离或成绩。
4. [试读](../../../core/evo_recovery/experts.py)每个有争议的位置最多产生两个额外提案。保留主队列和随机数状态，ASENA 使用独立控制器和帧列表，StreamVLN 使用独立生成器与缓存槽位。放行时直接使用原来的待执行动作，选中候选后直接接续其会话。单独记录原生 STOP、空计划、解析兜底和停滞停止。
5. [执行器](../../../core/evo_recovery/runtime.py)在每次物理恢复动作前保存预期和退出条件，每走一步重审，原地重启也算一次接管。物理移动后禁止恢复旧队列。无安全交还且模型明确弃权时结束尝试并记录 recovery_abstained，未提交的 STOP 不会记作到达。异常响应、超时和前缀错误会中断本次运行，保留原始记录，不伪造评分。

## 验收与结果

`events.jsonl` 保存观测、原生/试读提案、模型输入与回答、决策、支出和记忆，`rgb/` 保存全局帧，`result.json` 保存正式评分。开发模式另存 `A/point.json`。输出含原始指令与图像，仅用于本地审计。每次启动写入版本与本地源码副本。

[离线报告](../../../core/evo_recovery/evaluation.py)按相同任务和 seed 匹配裸专家或配对 A，SPL 含失败。报告救回、误伤、未接管失败、接管次数、零移动次数、外部步数、额外推理及耗时。配对模式的 A 包含候选准备耗时，不能把这个耗时当成原版导航延迟。

默认汇总不调用模型。显式传 `--judge local` 或 `--judge responses` 才会将画面发送给相应的独立验收上下文。判定窗口不传分支、控制者、改写理由及终局成绩。先确定事件与动作帧，随后用本地日志分配责任，区分 pass、fail、external、unknown，STOP 要求单列。无目标不纳入自主指标。再次接管前未能判定的保留为 unknown。自主完成的区间取 pass 为 1，fail 与 external 为 0，unknown 为 [0,1]。配对差值先在路线内平均，再对路线与场景分级等权。区间只表示未知标签的影响。

## 验证范围

```bash
python3 -B -m unittest discover -s tests -p test_evo_recovery.py -v
```

[CPU 测试](../../../tests/test_evo_recovery.py)使用可控的动作和判断序列。两套环境的 CPU 检查及真实 GPU 短前缀试读见[适配验证记录](run_20261216_adapters_01/README.md)。尚无完整在线导航成绩，未验证真实监督和恢复模型的端到端效果，未做人工语义校准。
