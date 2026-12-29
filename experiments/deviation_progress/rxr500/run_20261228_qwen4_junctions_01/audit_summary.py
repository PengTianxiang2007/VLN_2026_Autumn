"""Gather independent-window and per-mark reviews, with denominators and locations."""
from collections import Counter
from dev_report import HERE,load,table,write
from combine import which
from variants import BATCHES
from pathlib import Path
import sys

def run(dest):
    final=HERE/dest
    data=load(final/'comparison.json')['all']
    labels={'original':'原版','no_forks':'第四版','T':'T 读写'}
    rows=[]
    for key in ['control',*[k for k,(part,arms) in BATCHES.items() if part=='test']]:
        for r in table(HERE/key/'test_blind.csv'):
            if r['variant'] in data['versions']:rows.append(r)
    assert len(rows)==len({r['variant'] for r in rows})==len(data['versions'])
    assert all([r['positive'],r['negative'],r['uncertain']]==['43','20','33'] for r in rows)
    write(final/'blind_windows.csv',rows)
    lines=['# 岔路口复核和配对报警','',
           '全部版本使用相同的离线轨迹。SR 均为 315/500（63.0%），含失败的平均 SPL 均为 0.559249。以下复核仅用于评估，图像标注、导航结果、坐标和地图均未进入监督输入。','',
           '## 随机窗口中是否找得到岔路口','',
           '从其余 412 条轨迹的首次和普通监督中，以固定随机种子 20261228 抽出 96 个窗口，来自 79 条轨迹。抽取和标注时不显示任何版本的岔路预测。先看当时提供的画面，标出能辨认出两条不同可行通路的帧段。43 个窗口有明确的分叉，20 个明确没有，另 33 个无法确定。只要有一次存档落在明确帧段内，该窗口就计为定位到。窗口并非物理地点，连续窗口可能看到同一个路口。','',
           '| 版本 | 对准分叉帧的窗口 / 43 | 无分叉但记录的窗口 / 20 | 不确定且记录的窗口 / 33 |',
           '|---|---:|---:|---:|']
    for row in rows:
        key=row['variant']
        lines.append(f"| {labels.get(key,key)} | {row['located']} | {row['marked_negative']} | {row['marked_uncertain']} |")
    lines+=['','## 抽查实际写入的帧号','',
            '从指定版本这 412 条轨迹的存档中，按每条轨迹内不同的帧号等概率抽 60 条。核对记录帧、同一窗口内前后采样帧，以及当时位置附近的可行走地图。经过敞开的侧门也算。单一路径、仅有转弯、关闭的门和绕家具不算。远处才分流、出入口状态或楼层不清时列为存疑。不同帧可能指向同一物理路口。该项是图像和地图抽查，不是全量真值。','',
            '| 版本 | 抽样总体 | 涉及轨迹 | 可确认 | 存疑 | 明确误记 |',
            '|---|---:|---:|---:|---:|---:|']
    for v in data['transitions']:
        s=which(v,'test')
        f=HERE/s/(v+'_spotcheck.csv')
        if not f.exists():continue
        items=table(f)
        c=Counter(r['判断'] for r in items)
        population=load(HERE/s/'summary.json')[v]['forks']
        assert sum(c.values())==len(items)==60
        write(final/(v+'_spotcheck.csv'),items)
        lines.append(f"| [{v}]({v}_spotcheck.csv) | {population} | {len(set(r['轨迹'] for r in items))} | {c['通过']} | {c['存疑']} | {c['误记']} |")
    lines+=['','## 相对第四版，每条轨迹的报警有何变化','',
            '下表的每对数字依次为新增和减少。对失败轨迹，新增代表原先没检出而现在检出。对成功轨迹，新增代表多出的误报。合计接近也可能涉及不同轨迹。','',
            '| 版本 | 全程检出 +/− | 全程误报 +/− | STOP 前检出 +/− | STOP 前误报 +/− |',
            '|---|---:|---:|---:|---:|']
    for v,transitions in data['transitions'].items():
        change=transitions['no_forks']
        parts=[v]+[f"+{a['added']} / −{a['removed']}" for a in (change[k] for k in ('alarm_failed','alarm_successful','early_failed','early_successful'))]
        lines.append('| '+' | '.join(parts)+' |')
    lines+=['','## 记录数与位置','',
            '主指标是每条轨迹的不同帧号数，包含未记录的轨迹。另用回放中的三维坐标检查重复。相同位置按 1 毫米容差合并。最后一列按时间顺序只保留离已保留位置超过 1 米的帧，供估计记录密集程度。这种距离合并可能把相邻的不同路口合在一起，也可能把同一路口拆开。它不用于认定有效岔路或修改实际记忆。','',
            '| 版本 | 记录总数 | 单条中位数 | 单条 90 分位 | 合并相同位置 | 间隔超过 1 米 |',
            '|---|---:|---:|---:|---:|---:|']
    for r in table(final/'location_totals.csv'):
        lines.append('| '+' | '.join(r[k] for k in ['variant','records','median','p90','positions','spaced'])+' |')
    lines+=['','[查看 500 条对照](comparison.md) · [逐条统计](paired_500.csv)']
    (final/'audit.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':run(sys.argv[1])
