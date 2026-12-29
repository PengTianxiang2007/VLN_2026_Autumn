# 固定 20 例 RSI 前九轮可视化

[打开离线报告](../../../../../../outputs/agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_w0fail20_rsi10_ext_01/exports/rounds_1_9/index.html)。视图包括九轮 SR 和平均 SPL、案例成绩矩阵、20 × 9 条实测轨迹、RSI 机制、W0–W8 加载文件与逐行变更。单列 W9 用于查看第九轮形成的经验。记忆正文保留原文并提供机器翻译。

地图沿用 RxR 回放的 Habitat navmesh 切片，按首次报警高度生成。数据来自正式评分指定的 attempt、动作世界坐标、原版 trace 与参考路线。各轮均验证实际加载的 bank 哈希，接管轨迹移动计数与正式评分一致。折线图在每轮固定 20 项上计算，全程接管和原版为同批历史对照。

导出脚本为 export.py，页面模板为 view.html。translate.py 生成独立于实验输入的中文展示缓存。运行时读 outputs 下对应运行的 exports/rounds_1_9 缓存及评分。重新生成底图使用 StreamVLN 环境执行 python export.py --maps，再执行 python export.py。

离线 HTML SHA256 为 `66d873b0a8d28818a8d2fa1e77087f30dd5dd5d7ced96ef44d31851a92684f93`。2026-12-11 12:04 UTC 尝试发布到指定服务器，远端创建版本目录时返回 ENOSPC，未生成可用公网网址。

2026-12-11 12:16 UTC 清理发布服务器缓存后重试成功。[打开公网交互报告](http://134.175.18.101/vln/rxr_rsi20_w0_w8_20261211_01/index.html)。发布脚本已核对 HTML 与 20 个底图文件的远端 SHA256，以及公网入口的 HTTP 响应。
