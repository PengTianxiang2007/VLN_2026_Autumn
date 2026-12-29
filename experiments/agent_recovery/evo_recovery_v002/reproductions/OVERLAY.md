# EvoRecoveryNav 的 GPU 代码增量

这个压缩包用于已有 VLN_2026_Autumn 环境的项目内交接。它带有本轮新增的控制器、命令行、小型检查点、对照实验和制图脚本。执行导航只需要下文第一组入口。所有对照实验都独立于部署。需要复算已公开的统计或经验更新，可单独使用 EvoRecoveryNav_replay.zip，不必装 GPU 环境。

## 原环境和增量的边界

- 基准工作树的 Git HEAD 是 85b1f9e5bc3c761b07554b3c90387851a56120be。本次从已有的未提交适配继续开发，纯净检出该提交不能单独运行。原来的 `core/evo_recovery`、本地 StreamVLN 适配、模型和评测程序、MOON 适配以及配置属于已有工作区。
- `prerequisites.csv` 记录本地核心依赖的文件摘要。先在解压目录运行 `python3 -IBS check.py` 核对压缩包，也可以加 `--checkout 既有工作树的绝对路径` 核对代码依赖和同路径冲突。程序只读，不会把文件写进已有工程，不检查大型资源是否已安装。摘要标识可复现版本，不是签名。
- `VLN_2026_Autumn/` 内的目录与原工作树同层。增量只在已有环境的工作副本中使用，不要覆盖他人的修改。脚本按原目录层次寻找项目目录以上三级的 envs、resources。StreamVLN 和 MOON 的解释器及相机配置、OpenNav 数据和物理资源沿用原工作区。包里没有密钥、模型、RGB、原始指令、场景、输出目录或系统 Python 环境。任务 1136 示例只有已执行命令，不附带原始视图。
- 研究程序会读取注册时指定的开发数据和中间产物。既有运行编号只供审计。全研究历史保存在原工作区。轻量入口可用新的名字独立运行。原有的模型、数据和第三方代码分别遵循原许可。

## 从最短路径读代码

- 已有外部纠偏器时，从 `core/evo_handback.py` 的 decide 开始。输入是已执行的纠偏串、当前帧号和可选的历史图像截止点。给专家原指令、当前观察与按需提取八个槽位的接口。调用方关闭旧会话，恢复会话一直保留到导航结束。
- 需要从起点运行时，读 `core/evo_recovery_nav.py` 的 run。报警与反走在 `core/evo_resume`，固定 90° 的方向限制在 `core/evo_turnback/arc.py`，八个计数的更新规则在 `core/evo_turnback/choice.py`。命令行显式用 `--controller interface` 选这个版本。
- `--controller angle` 是独立的动作反馈版本，默认载入第 35 号训练的 12 个整数。`--controller release` 是替换提案再判别的对照。三个版本独立使用自己的 G4，不在同一轨迹级联。

在原工程的工作副本根目录执行。第一行只读配置。第二行整模常驻一张已分配的 GPU。将 `$GPU` 换成实际空闲且双锁可用的物理卡号。使用新运行名可避免与历史结果混淆。

```bash
bash scripts/evo_recovery_nav.sh inspect --controller interface --ids 11 70 447
bash scripts/evo_recovery_nav.sh run --controller interface --gpu "$GPU" --name handback_demo --ids 11 70 447
bash scripts/evo_recovery_nav.sh report --name handback_demo
bash scripts/evo_recovery_nav.sh evolve --name handback_demo
```

省略 `--ids` 使用完整 OpenNav-100，seed 100，每题含外部动作共 500 步上限。evolve 读取实走的一项反馈并另存 next.json。若同题重试，需另记重试预算。不能把同一组题更新后的累计命中当作跨任务泛化。

## 从篇章回到实验

在 experiments/agent_recovery/evo_recovery_v002 下，13 和 41 控制视角，37 控制平移，38 固定偏离后交换文字。42 是交还训练，43、52、53、54 是受控外测，55 是真实报警后的一次交还。35 与 36 是动作反馈的训练与冻结验证。46 检验更新能否胜过相同重试次数。rxr_metrics 只处理五条起终点不连通任务的失败 SPL 和敏感性分析。具体协议、分母、可比边界和真实轨迹在项目目录的 README 与逐项实验记录中。

本地项目的 casebook 使用原始指令及中文释义。增量提供生成程序与网页模板，释义表 casebook/zh.txt 与受许可的场景一样不随源代码分发。本项目工作区内已保留。该可视化完全独立于导航与反馈。
