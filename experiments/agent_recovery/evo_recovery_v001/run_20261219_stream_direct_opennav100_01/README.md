# OpenNav-100 · StreamVLN 报警后直接接管

**已完成。原版 52/100（52%，SPL 0.4558），V2 69/100（69%，0.5492），直接接管 62/100（62%，0.4872），相对原版救回 14 条、误伤 4 条。**

[三版配对结果](http://134.175.18.101/vln/evorecoverynav_streamvln_direct_opennav100_20261219_01/index.html) · [统计说明](http://134.175.18.101/vln/evorecoverynav_streamvln_direct_opennav100_20261219_01/EvoRecoveryNav_StreamVLN_Direct_OpenNav100.md) · [逐例 CSV](http://134.175.18.101/vln/evorecoverynav_streamvln_direct_opennav100_20261219_01/OpenNav100.csv) · [资料包](http://134.175.18.101/vln/evorecoverynav_streamvln_direct_opennav100_20261219_01/Results.zip)

2026-12-19 UTC。用户要求接在 ASENA 全量评测之后，运行一轮新的 StreamVLN 直接接管对照。用户明确选择沿用旧交还语义，允许零步交还，取消保留旧队列的放行和提前试读，取消额度保留比例。旧 OpenNav 从头运行版中有类似的控制权分工，旧版还使用不同的监督、预算与 RSI。本次采用同一冻结 M192 和 Codex V2 运行环境，独立实现这一个差异。

每次达到接管条件时，立即将控制权交给 Codex，记一次接管。它读取监督器记忆和实景，可移动、转向、边观察边纠偏，也可以认为这里已适合交还。交还只有一条接口，提交剩余指令给在当前观测上重启的 StreamVLN。旧缓存和未执行动作全部丢弃。专家首次动作在交还决定提交后生成。零步交还也触发完整重启并计入三次额度，最终 STOP 由专家提出、监督器审核并由专家提交。

- OpenNav-100 全量，从每个真实起点出发，任务不筛选、不回放。原生 StreamVLN、Qwen3.8-27B-FP8、M192 和 gpt-6.2-sol high。seed 100，监督服务 seed 2，共享 500 步，至多 3 次接管，每次最多 24 个外部动作。全程在线、无 RSI，监督器和记忆原样复用。无基于 ID 的修改。
- 参照为昨日原版 R2 与 V2 各 100 条固定结果。离线按 ID、seed 配对，含失败的平均 SPL，以同条件比较。两次独立运行保留原始波动。直接接管版同时去掉放行与试读，不能从单一对照中分离这两项各自的贡献。
- 原始参考为 core/rxr_handoff.py 的交还流程和 run_20261218_sol_filtered_01/sol04.py 的提交后生成接口。源码基于 85b1f9e 加未提交工作。命令与运行结果在确定卡号后补齐，数据在同名 outputs 目录。与上一轮共用当前本项目独占的 Qwen 服务，仅复用模型权重，所有路线记忆独立。

## 启动与版本

02:33 UTC 锁定清单与策略，GPU 0、5、7 为三路常驻专家，GPU 1 为先前 ASENA 任务启动的 Qwen。两个模拟交接检查已通过。零步与一步转向的检查均在接管后才可使用工具，放行和试读均不可调用，提交交还后只建立一次新会话并生成一次原生计划。没有为此额外运行导航任务。快照和清单见同名输出目录 launch.json、source/、policy.json。正式入口的哈希可用 frozen.sha256 核验。

从仓库根目录设置 D 为本实验目录。服务须为本项目自有的本轮 Qwen，端口由同次 ASENA 服务写入。不重跑旧目录。执行命令如下。

```bash
source ../../../envs/activate-streamvln.sh
python -B "$D/check_direct.py"
python -B "$D/full.py" --freeze
for gpu in 0 5 7; do
  tmux -L peng-vln new-session -d -s "s19direct$gpu" -c "$PWD" "exec bash '$D/nav.sh' $gpu"
done
python3 -B "$D/score.py"
```

03:37:34 UTC。ASENA 已在 GPU 0 和 5 完成各自队列，最后一条 1085 仍由 GPU 7 处理。为避免两卡空等，先在已释放的 0 和 5 启动本批次，待 7 完成再加入同一个队列。两批任务仅共用本机 Qwen 服务，仿真环境、导航模型、单路线记忆、任务统计互相独立。

03:43:33 UTC，确认 ASENA 全部完成且 GPU 7 无计算进程后，第三个 StreamVLN 进程启动，共用已锁定的任务队列。

## 结果与核对

完成 100 个唯一起点，耗时 1 小时 43 分 04 秒。GPU 0、5、7 分别完成 37、36、27 条。原版与首次实际接管前或未接管全程的 RGB、动作、预算和提案均一致。49 条触发，共 118 次接管、0 次试读，24 次原地交还、94 次移动后交还。原版失败且触发共 38 条，救回 14 条。外部移动 1482 步，对照 V2 为 622 步。原留出 50 条原版 28/50（56%，0.5080），V2 为 35/50（70%，0.5820），直接接管 31/50（62%，0.5001）。同一首报前缀的 39 条 V2 成功 23 条，直接接管 15 条。直接接管同时去掉放行和试读，不归因于单个因素。

无技术跳过。99 条由专家提交 STOP，171 按预算 500 步结束。166 第一次接管的 Codex 会话超时一次，已执行 24 个动作。沿用同一模拟器、帧、记忆和已用预算重试，无动作重放。总耗时 1514.1 秒，首次接管到评分 1462.2 秒，其中首次接管至超时 1336.5 秒，超时到实际交还 46.1 秒，后续到评分 79.6 秒。按一次导航任务计，保留技术等待与失败请求。

05:21:22 UTC 直接接管专家全部退出。用户另要求[新版](../run_20261219_stream_three_modes_01/README.md)，05:22:53 UTC 启动。GPU 1 监督器为后一轮继续服务。逐条配对用 score.py 复算。发布记录在 outputs/visualization_publishing/evorecoverynav_streamvln_direct_opennav100_20261219_01/publication.json。中英文、筛选、时序和下载已核对。以下四项均经远端与 HTTP 200 文件校验。

- index.html · 9d39e705f36323eefa2f11b2607c961a47f1c820b08c91030efea44aaed283c4
- EvoRecoveryNav_StreamVLN_Direct_OpenNav100.md · e81f25974da3b362525f27b3f871aa49cb470ff4d7b22b1333f60819b91a9b9c
- OpenNav100.csv · 7d7e97cd26b284d3f00db332ce78d8f2a7a55b7f7bcfa667e8ea5c18365f9669
- Results.zip · 0da7d04972f6996d674c0802a88225ce2ce7ecdfb83a791058e13d577fc9b24d

## 完成与交付

本轮交给下一组复用的共享 Qwen 已于 2026-12-19 09:33:21 UTC 正常退出。[最终释放记录](../run_20261219_stream_three_full_01/release.json)
