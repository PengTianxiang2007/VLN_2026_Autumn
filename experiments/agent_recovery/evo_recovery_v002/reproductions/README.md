# 最小运行入口

这个入口只运行一个冻结的 StreamVLN 和一个常驻的 MOON 判别器。每个任务从起点到结束只执行实际选出的分支。输入是自然语言、RGB、自己的动作与尚未执行的专家提议，控制器和角度更新器不看标注路径或终点。命令以用户目录 EvoRecoveryNav 为当前目录。GPU 必须有空闲显存和空闲预约锁，服务由本次进程启动并回收。检查状态不加载 GPU。

    bash run.sh inspect --state zero
    bash run.sh run --name first_real --gpu 0 --ids 11 447 --state zero
    bash run.sh report --name first_real
    bash run.sh evolve --name first_real

- **run** 省略 --ids 表示 OpenNav-100 全部，seed 100，500 步含外部动作。可用 --state zero 从 0° 开始，或 --state 后接一个 12 整数 JSON 的绝对路径。默认状态取 35 的第 4 块，发布时复制 G4.json 到本目录，用于部署评测。历史交还位置、语句切点与未来输入都不在该文件里。运行中途异常可使用原命令续跑，锁、任务、状态或源文件不一致会拒绝拼接。
- **report** 只在完整评分后处理结果，按相同 episode、场景、原文、seed 匹配原生 R2。该入口使用历史配对；36 的主表另有同进程同前缀原生分支。输出在 outputs/agent_recovery/evo_recovery_v002/reproductions/运行名。每题目录存冻结提交、动作、接管时长、专家结果。汇总见 paired.csv 和 summary.json，缺少同口径 Sol 完全接管的数据明确留空。
- **evolve** 只读取本轮实际执行的动作反馈和起始计数。只判断是否所有 scored.json 存在，不读取其评分。得到同目录新状态 next.json。指定 --state 传给后续独立任务，当前轮不会变更。若在同一评测集合上反复更新，应标为开发或在线适应。不要把这种分数标注为训练建筑与验证建筑隔离的测试。
- **inspect** 只核验数据集、模型外状态、控制角和样本量。未激活 StreamVLN 环境直接运行系统 Python 时，仓库原资源路径可能指向未挂载的旧 NAS。建议使用上述 run.sh，该脚本只在子进程内执行本项目现有的激活脚本。

程序在 [scripts/evo_recovery_nav.py](../../../../scripts/evo_recovery_nav.py)。批量的多卡学习和匹配对照分别按 [35](../run_20261226_35_scenes/README.md) 与 [36](../run_20261226_36_frozen/README.md) 的协议执行。主策略的动作与反馈函数位于 [core/evo_turnback](../../../../core/evo_turnback)。

随代码附上 native_r2.json。它逐条来自历史 run_20261218_native_repeat_01/round2 的 100 份 result.json，含原文 SHA256、任务 ID、场景、分数和原始文件摘要，不依赖历史输出目录。文件 SHA256 c30ba8de073edb3c679b86c7a350e21f5e01827dcd42ba13792507cbecf3f65e。在加载模型前仅核对完整性。所有任务成功写盘后报告程序才解码参考成绩。运行时不会用对照结果选择是否接管。

### 可选的终局反馈

运行 inspect 或 run 时传 --controller release 即可切换到 44/45 的控制器，默认文件是 release_G4.json。其四个数对分别是解除报警与继续报警两组的 D（在原地重启）和 V（回退至最后一次前进）各自的成功数与试验数。状态文件与 angle 的 12 个分数分开保存。--state zero 从空计数开始，两组均选 D。该入口按冻结策略执行，一轮内没有探索，不能靠零计数时始终选同一种操作收集另一种操作的结果。规范的分块探索训练见 [44](../run_20261226_44_reconsider/README.md)。evolve 自动识别运行时的反馈接口，对 release 仅读取 terminal.json 中实际所选的单个终局及条件。需要一个可靠的任务结局信号。对 angle 仍只接触动作。不同评测之间不自动沿用 next.json。

    bash run.sh inspect --controller release --state zero --ids 11 447
    bash run.sh run --controller release --gpu 0 --name release_demo --ids 11 447 --state zero
    bash run.sh report --name release_demo
    bash run.sh evolve --name release_demo

2026-12-27，PYTHONPATH=. python3 -B tests/test_evo_recovery_nav_cli.py 通过。用无可读分数的临时完成标志核实不同控制器使用不同更新通道，且不接受缺少完成记录的块。已评分任务的反馈若用于后续训练，只能宣称同批经验适配。禁止把下一状态回代同一评测后再称冻结测试。

默认状态与各自的 .source.json 配套使用。文件包括原实验目录、四次更新的输入输出摘要、反馈摘要和 UTC、原始启动清单摘要。CLI 在使用默认状态前核对来源、字节摘要和解析后的状态摘要。自定义状态需显式 --state。运行的 README、封存源码和结果均位于该运行的输出目录，项目代码本身不需写权限。需要在 Git 工作区内运行，模型、场景和环境来自本机配置。通过 bash run.sh inspect --state zero 可以先检查数据和环境。

### 外部系统已经纠偏完毕

不要求二次运行检测器或再走一次反向路线。可直接调用 [core/evo_handback.py](../../../../core/evo_handback.py) 中的 decide。它使用 42 的八个整数与相同的选择逻辑。与两种整程策略分别评测。输入是从外部接管开始到实际交还为止的原子动作序列，以及到交还为止的全局帧号。F 前进 0.25 m，L、R 各转 15°。必须出现真实前进，原地重启不在这一选择器的训练分布内。默认使用交还前所有可采的历史。若恢复器在结束前还有观察用的转向，cutoff 可传实际转向开始前的帧号，严格排除该帧及之后的图像。将实验 43 的额外六转纳入动作但排除在历史外时，应传 h−6。

从仓库根目录运行，--state zero 演示无经验规则，不加载 GPU。省略该选项会从本目录读取 42 发布的 interface_G4.json 和随附的 source 文件。

    python3 -B -m core.evo_handback --frame 38 --correction RFFLLLLLL --state zero

程序中传入已常驻的 StreamVLN 专家、原始全文、当前 RGB-D 观测和可按帧号取回旧 RGB 的函数。调用前停止原会话的执行，不保留待执行队列。第一个动作块只生成一次。以下 world.step 使用项目的整数动作接口。

    from core.evo_recovery import ACTIONS
    from core.evo_handback import load_state, decide, next_block

    bank = load_state()
    d = decide(bank, frame=frame, correction=executed)
    with d.resume(expert, instruction, world.obs, rgb_at) as (session, proposal):
        i = frame
        while not world.done:
            world.step(ACTIONS.index(proposal["actions"][0]))
            i += 1
            if not world.done:
                proposal = session.propose(world.obs, i)
    feedback.append((d, int(world.score()["success"])))

在一个完整的**学习块**结束以后用 new_bank = next_block(bank, feedback) 得到新字典。请按任务顺序写入，每个任务只贡献实际执行的终局位，无法取得终局时跳过该条。新状态只传给下一块。本函数对每一条反馈更新一次，调用者负责唯一性。探索时可用 explore=True 在许诺选择之前反转默认臂，42 的预排方法见该实验。测试过程中不更新。模型参数、RGB、文字和队列都不存入计数。两项 CPU 测试见 tests/test_evo_handback.py。verify_interface.py 在 42、43 出表之后复算公开接口和当时的提交，将 --held 加入即可核对 52。

### 一个完整交还示例

2026-12-27 03:18 UTC。登记软件复现，不作为新增评测。使用 13 中已经公开的题 1136，R2R-CE、seed 100、500 步。原有 13 步偏航前缀、21 步物理纠偏和两种 6 步受控转向完全不变。运行时仅需从起点执行动作和保留指定 RGB，不需要旧档案或读出成绩。以 42 正式锁定的选择重跑两个朝向，每个朝向只运行当前选中的一次完整接续。两次均为外部参考辅助，禁止计入 OpenNav-100 和新的独立证据。目标是核对公开 API（包括 resume 生成器、历史首块、完整接续和终局）能否复现研究用分支，角度读数、选臂、首批动作、全轨与计时均存档。退出后另从旧表复核同臂。已有未提交代码和 Git 85b1f9e。

从工作区 EvoRecoveryNav 目录执行第一行仅检查 CPU 逻辑。去掉 --state zero 使用 42 的正式发布状态。执行第三行时省略 --state，GPU 整模常驻两种朝向。每个新示例用独立运行名。

    bash run.sh handback --state zero
    bash run.sh handback
    bash run.sh handback --name example_1136 --gpu 0

两个方向模拟同一已完成的受控恢复，记录为独立条件。受控示例不更新经验。没有物理纠偏的部署需求请使用整程 run 子命令。

脚本 [evo_handback_example.py](../../../../scripts/evo_handback_example.py) 不需要读取旧试验结果。两条前缀来自 13 封存的动作，末段六次额外观察用转向不写入历史。示例使用两次独立的起点重放，只在交还点启用专家。与 13 一样，重启的第一批提案单独保护提示随机状态。对照复核通过 python3 -B "$X/reproductions/check_example.py" example_1136 另行执行，需要原工作区中配套的 13 档案。此复核不进入控制器。

03:19:13 UTC，bash run.sh handback --state zero 的两个读数分别为净转角 15°、105°。初始选择均为原文冷启，交还为第 40 帧。

03:42 UTC 更新。脚本中的固定回放预先知道截止帧 34，可在到达 0、4、8、12、17、21、25、29 时各存一次原图。选择器只在动作实际完成后决策。若选冷启，例程不向专家发送任何过去图像。读完第一块即释放外部字典。PYTHONPATH=. python3 -B tests/test_evo_handback.py 对冷启和八帧输入都验证了旧图读取时刻。**八个输入槽不等于在线系统总共只存八张图。** 自主导航时报警和最终交还帧事先未知，需要可回读的前缀。整程评估中的临时 RGB 还供检测和选锚使用，保留到该题结束，归档包仅收 JSON。

### 只核对物理时刻与交还槽位

从仓库激活 StreamVLN 环境后使用 CUDA_VISIBLE_DEVICES='' HABITAT_SIM_LOG=quiet MAGNUM_LOG=quiet python -Bu "$X/reproductions/check_angles.py"。该检查用 43 已有位置和真实可走网格，从起点走至同一恢复点并额外转六步。以时间编号代替像素、以固定 STOP 代替模型，检查 53、54 中两种会话的接续时刻及内外图像地址。仅验证几何与接口，不生成模型结果。03:55:31 UTC，63 条全覆盖，共 268 次接收者时序检查通过。

### 把八个计数直接用于从起点导航

这是 [55](../run_20261227_55_handoff_online/README.md) 的单轨入口。它读 [42](../run_20261226_42_interface_train/README.md) 的 interface_G4.json，不串联 35 或 44 的状态。固定 MOON 触发，行动前暂停。没有报警继续原生，报警但无法回退则原地清空。可以回退时按动作折返，尽量在与指向报警处的方向至少相差 90° 时交还。最后一次前进后净转角和当前帧号交给 core/evo_handback.decide。按查表结果给全文冷启或 [0,h) 的 8 张历史槽位加当前图。返回动作执行前就可知道 h 是哪一帧，因而只需在反走期间保留这些指定帧。自主导航最初到警报期间仍使用临时 RGB 记录。

    bash run.sh inspect --controller interface --state zero --ids 11 70 447
    bash run.sh inspect --controller interface --ids 11 70 447
    bash run.sh run --controller interface --gpu 0 --name interface_demo --ids 11 70 447
    bash run.sh report --name interface_demo
    bash run.sh evolve --name interface_demo

省略 --ids 可评全部 OpenNav-100。第二行起用完成检查后发布的 42 G4。evolve 只读任务完成标记和 terminal.json，只有实际发生物理回退的题提供一个反馈位。没有交还选择的题写 null。该命令没有探索，按已经执行的输入更新计数。next.json 只应在之后的任务上使用。若只靠冷启启动且从未探索另一项，另一项的效果无法从数据学习。要从头学一版策略，使用 42 的分块探索协议。训练样本由参考路径辅助，正式在线测试不向控制器提供该信息。脚本完整的受控比较和从早到晚的原始版本都留在各独立实验下。

04:16:21 UTC。export_state.py angle 0b9cbdfec9a32a1a060d8f83f89798847645f885e9e5efc89671aa97fa6bbdba 已通过四次发布链检查。用 bash run.sh inspect --ids 11 70 447 读取正式 G4，显示角度 60°。

### 可选的临时图回收

仅运行 55 的单轨控制器时，可添加 --expire-rgb，在使用完一张图后释放临时目录里的 PNG。每题单独建目录。其他策略需要访问更早的 b，不接受这个选项。每题 scored.json 的 scratch_png 字段记录实际峰值和若不释放的张数。原始帧、专家内部上下文与模型占用是三项不同开销。这里仅改变临时 PNG 的寿命，保留事件日志与输入、观察的哈希。正式 55 未开此选项。

    bash run.sh run --controller interface --expire-rgb --gpu 0 --name expire_demo --ids 11 70 447

2026-12-27 05:32 UTC。启动参数测试两项通过，过期边界、旧目录保护、相同图像字节的测试三项通过。初次测试对旧目录的预期异常类型与 Trace 的实际 FileExistsError 不同，已修正测试并删除重复检查。

### 脱离模拟器复核规则

在项目根目录执行 python3 -IBS "$X/reproductions/kit.py" 可从公开的 35 动作反馈和阶段复核表构建开发用 ZIP。2026-12-27 05:52 UTC 已独立解压到临时空目录，从零复现 48、41、47、39 次动作反馈后的四轮规则，四份实际发布摘要一致。50 个复核组、304 组条件和 116 个配对检验通过。这只是初次冒烟，最终版在所有任务评分后由 --final 打包并复核五个更新通道以及 59 的逐楼反馈回放。

### 代码增量与环境核对

从原仓库根目录运行 `python3 -IBS "$X/reproductions/overlay.py"`，在 outputs 同路径生成开发用 ZIP。带 `--final` 才把交付版写入项目入口。同目录 [OVERLAY.md](OVERLAY.md) 解释与现有项目的依赖关系。本包没有预装模型、历史目录或完整 GPU 环境。它保留新的 core、scripts、实验与检查源码，以及三个训练得到的默认状态。07:12:22 UTC 首次解压核对通过，377 个文件项，匹配 43 个既有源文件与适配依赖，未发现冲突。基准工作树有既有改动，单用 Git 提交号不足以重现当前环境。

### 如何从零获得交还策略

--controller interface --state zero 的冻结执行只会选择冷启。反复把该结果传给 evolve，历史试验数仍为零。训练需显式探索。见 [KIT 的 15 行复算](KIT.md#从空表开始学习) 和 [training_block](../../../../core/evo_handback_training.py)。每批从已发布的八个计数出发，按事先指定的交还顺序探索，每题执行一次。批内不改计数，批末统一更新。在线使用默认已发布的 G4 无需探索。如果个人运行改变了纠偏器或顺序，必须执行实际选中的那条接续才能合法更新，不能沿用另一种输入的成功位。

### 从用户入口实机复现的抽查设计

登记于 2026-12-27 08:28 UTC。Git 85b1f9e 加本地增量。只检验运行路径和评测路径是否一致。独立启动独立的进程和模拟器，seed 100，500 步，固定发布的 G4，无额外反事实支路。使用前述快速示例同一批 11、70、447，覆盖不报警、回退后的小转角与大转角。三套控制器分别与 36、45、55 正式开分后的轨迹相核对，55 入口额外开启 --expire-rgb。保留原生分数、选择分数和 SPL、行动与接管步数、耗时和更新后的状态，逐例存放 agreement.csv 及各自 paired.csv。受控交还 1136 另比 13 的实际两臂，含深度、颜色和指定历史哈希。输入文件相同，不计算独立样本，不计入假设检验。若正式任务还在运行，先让其按原定顺序完成，再核对此入口。

```bash
# 从仓库根目录运行，设置 P、X、GPU
for m in angle release interface
do
    more=()
    if [[ "$m" == interface ]]; then more=(--expire-rgb); fi
    bash "$P/run.sh" run --gpu "$GPU" --controller "$m" --name "public_$m" --ids 11 70 447 "${more[@]}"
    bash "$P/run.sh" report --name "public_$m"
    bash "$P/run.sh" evolve --name "public_$m"
    python3 -B "$X/reproductions/check_run.py" "public_$m"
done
bash "$P/run.sh" handback --gpu "$GPU" --name example_1136
python3 -B "$X/reproductions/check_example.py" example_1136
```
