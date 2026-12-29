# memorybank说明版

2026-12-20 15:56 UTC 提交后台队列。StreamVLN 从零开始，M192 Qwen27B 全程监督，T2 自建 Harness，普通分组2，GPT-6.2-sol high。

只替换工具注册表里 [memory](memory.txt) 和 [observe](observe.txt) 的 description。保留完整时间、空间和进度记忆，包括岔路的 exits、choice、via。主提示、输入 schema、工具实现、监督与交还方式不变。两组预生成配置已逐项核对。没有复用旧轨迹。

| 清单 | 选取方式 | 完整记忆历史对照 |
|---|---|---|
| [OpenNav-100](opennav100.txt) | 全部 | 普通分组1 02b，66/100 |
| [扩展 200](extra200_all.txt) | 上一轮 extra300.txt 按原顺序取前 200，未按成绩筛选 | 普通分组2，138/200 |

两组共 300 个不同 ID。原组跑 OpenNav-100 及扩展集末 85 条（extra200.txt），并行组跑扩展集前 115 条（extra200_parallel.txt）。两组各自结束释放。历史对照存在模型随机性和分组差异。运行 compare.py 按已计分 ID 配对，分别查看救回和损失。

后台会话为 tmux -L peng-vln 的 mem300-manual。日志位于 outputs/agent_recovery/evo_recovery_v001/t2_harness/mem300-manual.log。结果目录按本目录名、组名和启动时间命名，service 目录保存监督日志。receiver.sh 从私有管道接收密钥，manual.py 等待空卡并启动评测。

并行组使用 parallel.sh 与 parallel.py，GPU 2 监督、5 和 7 导航。会话 mem300-manual-parallel，日志 mem300-manual-parallel.log。
