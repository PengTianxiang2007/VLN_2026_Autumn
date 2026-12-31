# V3-B 自建 Harness · 两位专家 500 条

2026-12-30 17:00 UTC · [自建 Harness V3-B 俯视回放](exports/map200_01/README.md)已[发布 200 条](http://134.175.18.101/vln/v3b_api_recovery_map200_web_20261230_01/index.html)。从前批 500 条中选取 StreamVLN 120 条、ASENA 80 条，含全部 146 条接管。仅展示地图，支持原版与 V3-B 逐步对比。

2026-12-30 16:33 UTC · [自建 Harness 600 条常驻交接](../run_20261230_v3b_rxr_de_01/handover/README.md)。前批 500/500 已全部评分。GPU 2、3 及 0、5 随早结束的进程退出，剩余 GPU 6、1 和 4、7 的导航与监督模型均直接接续。已取得新批首条评分。StreamVLN 先跑，ASENA 等待可用卡对。

2026-12-30 15:11 UTC · [自建 Harness V3-B 追加 600 条](../run_20261230_v3b_rxr_de_01/README.md)已排队。按最新要求等 500 条全部正式评分后再跑 StreamVLN、ASENA 各 300 条，沿用 RxR D、E 各 150 条。自建 API 直连 Sol high，最多 15 路 Recovery。旧版 Codex 队列保持停止。

2026-12-30 12:36 UTC · [V3-B 500 条追加 GPU](scale_out/README.md)。保留 GPU 4、7 运行 StreamVLN OpenNav，GPU 1、6 加入 ASENA RxR F。两组共用原调度池，继续检查余下卡对。已注册的全部常驻服务见输出目录 `concurrency.json` 的 `residents`。

## 2026-12-30 12:28 UTC 续跑

Codebot 直连恢复后，按用户要求在原目录继续 497 条未评分任务。原有 3 条正式评分保留。断线时四条未完成的导航从各自起点重跑，旧尝试与效率日志保留。工作区基于 `95af2d640ed6d269068e0be307807153799e0e65`，启动前四组的代码快照和协议均通过原入口校验。三组消融已完成 300/300，沿用下方 `start.sh` 入口，不再连接旧的交接进程。

调度器 1578823 于 12:28:48 UTC 派发，tmux 服务 `ptx-v3b-resume-1230-1228`，会话 `evaluate`。12:28:57 UTC 首对 GPU 4、7 启动 StreamVLN OpenNav。继续按空闲检查自动增加到最多四对，恢复会话合计上限 15。输出目录的 `restart_20261230_1228/` 保留中断状态和原停机标记。当前进度见 `status.json`，效率表由原统计进程入口自动刷新。

续跑前直连 Sol high，短请求 3 次均值 2.90 秒。固定 18 图的两次 V1 请求分别耗时 10.29 和 8.83 秒。V3-B 用上次中断的 StreamVLN 11 和 ASENA 70 快照并发复核，各调用两次 observe、三次 API，分别用时 23.81 和 23.08 秒。全部 11 次请求均为 HTTP 200。测速仅用于确认连通性，记录在上述目录的 `diagnostics/`，不进入正式评分和效率统计。

2026-12-30 11:01 UTC 已按用户要求停止。Codebot 直连和代理连通性检查均超时，四个在途任务停在首次复核，未计入评分。已完成的 3 条均未触发 Recovery，不能用于判断 API 恢复效果。8 张 GPU 已释放，断线监控和自动续跑已关闭。保留已评分结果、未完成的尝试记录和效率日志。下方命令记录历史启动过程。

2026-12-30 UTC 登记。以自建 Responses Harness 接替原生 Codex，评估导航效果、效率和并发行为。基于 97912868e306dab573976c3e703f0e7d714f5d62 和当前工作区。仅在[三组记忆消融](../../codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)各正式评分 100 条后开始。之前取消的 RxR D、E 600 条不在本轮内。

| 任务 | 数量 | Codex V3-B 配对来源 |
|---|---:|---|
| [StreamVLN OpenNav](stream_open100/README.md) | 100 | [B 完整版](../../codex_branch_v002/run_20261229_v3_prompt_01/b_full/README.md) |
| [ASENA OpenNav](asena_open100/README.md) | 100 | [双专家补充评测](../../codex_branch_v002/run_20261230_v3b_transfer_01/asena_open100/README.md) |
| [StreamVLN RxR F](stream_rxr150/README.md) | 150 | [双专家补充评测](../../codex_branch_v002/run_20261230_v3b_transfer_01/stream_rxr150/README.md) |
| [ASENA RxR F](asena_rxr150/README.md) | 150 | [双专家补充评测](../../codex_branch_v002/run_20261230_v3b_transfer_01/asena_rxr150/README.md) |

保留原任务顺序，导航 seed 100，监督 seed 2。按专家、数据集、任务 ID 和 seed 配对原版和完整 Codex V3-B，以正式评分的唯一任务计算 SR 和含失败的平均 SPL。重新运行导航和 Qwen4 完整 MDW，正常每 10 步异步监督，STOP 同步。共享 500 步预算、最多三次实际恢复，单次接管不另限动作。历史轨迹、判断和评分不进入本轮代理。

## 迁移边界

沿用冻结的 [B 提示](b.md)、三段输入、字段说明、原图编码和五个工具。复用原 PromptAgent、PromptGate、BranchRecovery 和共享导航调度。每次报警从完整的历史文字记忆开始，无预加载图片。模型按需使用 observe 查看帧，移动工具按真实步数返回观测。明确误报保留原专家与待执行动作。偏航或证据不足释放专家，原仿真、位置、动作预算、监督状态继续保留。选择阶段可观察和转向，确定原地改写或物理回退。执行阶段对准正确支路，复用未完成原文并交还空闲的同组专家。每次报警只保留一个会话，三次输入共享此前回复、图片、工具结果和服务返回的加密推理项。后续新的报警依照 V3-B 重新建会话，显式保留此前交还信息。

[API 实现](../../../../core/v3b_responses.py)调用项目内 ResponsesTools，直连 Codebot Responses，模型为 gpt-6.2-sol high，普通速度，不开 fast，关闭环境代理、重定向和并行工具调用。直接使用函数工具接口，复核输入、提示正文和动作回调不变。客户端维护上下文，按请求发送历史。工具调用 ID 去重。连接和发送超时 600 秒，读取 1200 秒，单次模型请求至多 6 次尝试。外部 API 的缓存、上下文传输和内部行为可能与 Codex 不同。

[调度接入](../../../../scripts/v3b_api_pool.py)最多使用四对空闲 GPU，整模常驻，至多 4、4、4、3 个仿真实例。全局上限为 15 个同时进行的报警会话，三个阶段合计共用名额。复核时先保留专家，确认恢复后可让专家执行其他任务，交还优先。遇到 429 沿用共享池的退避和逐步恢复机制。仅调度本轮注册的四组，不恢复取消的批次。

## 启动与统计

2026-12-30 08:27 UTC · 完成配置登记和本地模拟验证。核对 500 个历史评分和 500 份效率明细。模拟 HTTP 和仿真覆盖误报、原地改写、证据不足后的物理回退、跨专家交还和 15 个并发名额。未在消融前使用 API 跑正式样本。准备阶段的 ZIP 临时文件名冲突已修正，早期无任务的注册快照保留在 outputs 同级目录 preflight_20261230_0826_before_zip_fix。

独立 tmux 服务 ptx-v3b-api500-1230，会话 evaluate，调度 PID 1297817。08:27:21 UTC 进入 waiting_for_ablations，当时前序正式评分 87/300。每 30 秒检查前序三组的终态、正式任务 ID、seed、在途与未完成重试。等待不占卡、不调用模型。通过后自动运行，凭据经终端隐藏输入，由调度进程持有，只经本次运行的私有认证 Unix 套接字提供给已取得名额的进程。若需重启，在仓库根目录使用下列命令，同一目录的调度锁和任务锁避免重复执行。

~~~bash
H=experiments/agent_recovery/api_branch_v001/run_20261230_v3b_500_01
R=outputs/agent_recovery/api_branch_v001/run_20261230_v3b_500_01
../../../envs/streamvln/bin/python -B "$H/prepare.py"
bash "$H/start.sh" --prepare-only
tmux -L ptx-v3b-api500-1230 -f /dev/null new-session -s evaluate -c "$PWD" "umask 077; exec bash '$H/start.sh' >>'$R/dispatcher.log' 2>&1"
~~~

输出见对应 outputs 目录。dependency.json 给出前序状态，status.json、concurrency.json 和 scheduling.jsonl 记录正式运行进度、并发与限流。各组 launch.json 和 source 保存运行快照。各组 paired.csv 按正式评分配对，summary.json 单列中断与在途。启动正式评测后，[效率记录](efficiency/README.md)每分钟刷新并在结束时做最终汇总。每轮工具、模型用量、HTTP 尝试及 Qwen 监督分别记录。

### 2026-12-30 UTC 原卡交接

10:18 UTC 仅替换了上面仍在排队的启动进程。接续入口改为[原卡交接](handover/README.md)，tmux 服务 `ptx-v3b-handover-1230` 的 `evaluate` 会话，调度 PID 1499635。原消融仿真、导航和监督进程未被重启。10:19:44 UTC 禁读进度组全部评分写入后取得 GPU 1 和 0 的常驻服务，另一路继续完成消融。批次顺序、任务清单、模型和 15 路恢复上限不变。上方启动命令只记录最初的排队方式，当前批次无需重复启动。

10:25:44 UTC 三组正式评分均满 100 条，10:25:45 UTC 启动 500 条自建 Harness 评测。首组复用原 GPU 1 和 0 上已加载的服务。其余三组在空闲检查后分别加载到 GPU 3 和 2、6 和 5、4 和 7。实际进程与交接记录见[交接说明](handover/README.md)。

## 2026-12-30 11:01 UTC · API V3-B 调度记录 1499635，已中断 3/500。

stream_open100。暂无评分。

asena_open100。原版 1/1（100.0%），SPL 1.0000。Codex 1/1（100.0%），SPL 1.0000。API 1/1（100.0%），SPL 1.0000。

stream_rxr150。原版 0/1（0.0%），SPL 0.0000。Codex 0/1（0.0%），SPL 0.0000。API 0/1（0.0%），SPL 0.0000。

asena_rxr150。原版 1/1（100.0%），SPL 1.0000。Codex 1/1（100.0%），SPL 1.0000。API 1/1（100.0%），SPL 1.0000。

## 2026-12-30 21:56 UTC · API V3-B 调度记录 1578823，已完成 500/500。

stream_open100。原版 52/100（52.0%），SPL 0.4558。Codex 68/100（68.0%），SPL 0.4998。API 67/100（67.0%），SPL 0.4941。

asena_open100。原版 76/100（76.0%），SPL 0.7063。Codex 82/100（82.0%），SPL 0.7188。API 83/100（83.0%），SPL 0.7197。

stream_rxr150。原版 87/150（58.0%），SPL 0.5008。Codex 108/150（72.0%），SPL 0.5692。API 114/150（76.0%），SPL 0.5855。

asena_rxr150。原版 103/150（68.7%），SPL 0.6001。Codex 125/150（83.3%），SPL 0.6677。API 121/150（80.7%），SPL 0.6603。
