# 生成研究简报和本地原始观测对照

从仓库根目录执行。X 代表 experiments/agent_recovery/evo_recovery_v002，Y 为对应 outputs 目录。需要 reportlab 4.5.1、PyMuPDF 1.28.2 和 Pillow 12.3.0。当前会话在 /tmp/peng-evo-1226/report 隔离安装，不改原有导航环境。布局使用 PyMuPDF 提供的简体中文字体和 ReportLab 自带的 Vera，图表以矢量形式嵌入。文字引用链接可以点击。

    export PYTHONPATH=/tmp/peng-evo-1226/report
    mkdir -p "$Y/document"
    python3 -B "$X/document/evidence.py"
    python3 -B "$X/document/views.py"

evidence.pdf 即 EvoRecoveryNav/brief.pdf。读取 19 已核对的条件统计、figures 的题 498 轨迹和两种模型的条件对照图。views.pdf 即 EvoRecoveryNav/observations.pdf，由 12 开发组 498 的归档中原始 PNG 嵌入，校验 84 帧相同、第 88 帧不同。实际决策是报警时清空，图中的其它选择均是条件对照。图像不出本地工作区。文献原件及版本见 EvoRecoveryNav/papers/manifest.csv。

完整中文报告以 study.py 生成，在相同 Python 环境从仓库根执行 python3 -B "$X/document/study.py"。成功写入 "$Y/document/EvoRecoveryNav.pdf"。首个案例来自开发组，第二页读取历史 100 题与实际交还，不与严格受控回归的样本量相加。排版程序逐页检查内容边界、缺字、脚注与书签，PDF 含可点击论文来源。英文稿的源码和编译程序在工作区 EvoRecoveryNav/paper/，编译时需要兄弟目录 figures、papers。
