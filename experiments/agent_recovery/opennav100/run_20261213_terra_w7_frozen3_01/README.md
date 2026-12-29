# ASENA + 自建 Harness，Terra W7 冻结记忆三次平行评测

**已停止，调度方式有误。** 用户要求三个导航进程共享一轮 100 个任务。2026-12-13 10:07 UTC 停止三份重复队列，原调度器将主动终止记为 failed。旧进程、服务和 GPU 已释放。[单队列续跑](../run_20261213_terra_w7_shared_01/README.md) 从 43 份评分中按 episode 去重保留了 17 份。以下为原启动记录。

2026-12-13 UTC，已启动。版本为 85b1f9e 加本地变更。沿用 [ASENA Terra](../run_20261212_asena_rsi6/README.md) 的 OpenNav100 同一批 100 条指令和 seed 100，三次独立重跑都从原始起点出发，都读取第七轮复盘得到的 W7。与原 Codex 第八轮配对。三次使用独立输出和每例私有工作区。只评测，禁止生成 W8 和调用复盘模型。

自建 Responses Harness 直连 gpt-6.1-terra，high，default。原 Codex 对照请求了 priority。ASENA 常驻 GPU，Qwen 本地监督，500 步首段，首次报警后共享 300 步，最多三次干预。三个独立队列优先处理交还，接管期间导航可继续取其他任务。接管进程上限合计 20。根据可用显存分配 Qwen 服务，实际分配见 launch.json。

在仓库根目录激活环境，使用标准输入安全提供一行密钥。原始分数、接管日志、评分和直接调用记录均保存在[本次输出](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_frozen3_01/)。续跑只复用相同任务、版本和配置。

```bash
source ../../../envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/opennav100/run_20261213_terra_w7_frozen3_01/launch_frozen.py
```

## 启动记录

2026-12-13 09:51:17 UTC，tmux 会话 `opennav-terra-w7-frozen3-01`，主进程 4116118。三路 Qwen 分别在 GPU 7、5、3 加载，计划配对 ASENA 2、0、1。GPU 4 和 6 用于接管仿真。W7 SHA256 为 `78082d4eab3294c05f048fb8c102622c8de543dbc04cc87769a15fa8e9b7b170`。在主进程内通过私密提示读取密钥，再通过标准输入传给各队列。启动前 09:50:52 空输入检查在加载前退出，无评分或模型调用。

- [调度记录](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_frozen3_01/launch.json)
- [控制器日志](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_frozen3_01/controller.log)
- [实际源码快照](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_frozen3_01/source-20261213T095104Z.tar.gz)
- [队列一](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_frozen3_01/trial_1/status.json) · [队列二](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_frozen3_01/trial_2/status.json) · [队列三](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_frozen3_01/trial_3/status.json)

同名 trial 的任务恢复从已评分项或已保存的待处理阶段继续。每个 trial 的 round_8 独立保存，三次都只用 W7。任何一次都不读其他重跑的轨迹、分数或私有经验。服务退出和显存检查记录在 released-时间戳.json。

09:52:49 UTC 三个 Qwen 服务的模型检查通过。09:52:53 三个队列均已派发 episode-7，分别还有 99 个任务待调度。三路为未更新的 W7，均使用 default。各队列首段导航与监督的 GPU 分别为 2/7、0/5、1/3。接管池为 7、7、6 个可按需启动的进程，GPU 4、6 各 10 个名额。后台任务结束时调度器负责释放对应服务。
