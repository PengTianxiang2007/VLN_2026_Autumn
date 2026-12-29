"""Unify completed trials, check the paired rows and reuse AJ's offline position counts."""
import sys
from stats import HERE, OUT, AJ, read, write, load, split
from merge import process
sys.path.append(str(AJ))
from location_counts import locations

def run():
    waves = [HERE / ('wave' + str(i)) for i in (1, 2, 3)]
    plans = {}
    for wave in waves:
        part = load(wave/'plan.json')
        assert not plans.keys() & part.keys()
        plans.update(part)
    process('final', plans)
    dest = HERE/'final'
    summary = {r['variant']:r for r in read(dest/'metrics.csv')}
    cost = [r for path in [HERE/'control', *waves] for r in read(path/'budget.csv')]
    assert [r['variant'] for r in cost] == list(summary)
    for row in cost:
        recall = summary[row['variant']]['alarm_tp']
        assert row['tp'] == recall and int(row['turns']) == 3864
        assert 0 <= int(row['before']) <= int(row['inclusive']) <= int(row['ever']) <= int(recall)
    write(dest/'budget.csv',cost)
    tasks = {k:{'轨迹':k} for k in split['all']}
    fields = []
    for budget in cost:
        v = budget['variant']
        data = load(OUT/'final'/(v+'.json'))
        assert set(data) == set(tasks)
        for k, row in tasks.items():
            row[v+' · 记录帧号'] = ' '.join(str(f['at']) for f in data[k]['records'])
        records = [f for task in data.values() for f in task['records']]
        chosen = [f for f in records if f.get('choice')]
        latest = sum(f['via']==f['via_views'][-1] for f in chosen)
        two = sum(len(f.get('exits', []))==2 for f in records)
        more = sum(len(f.get('exits', []))>2 for f in records)
        r = summary[v]
        assert v=='AJ' or two+more == len(records)
        assert len(records)==int(r['stored']) and len(chosen)==int(r['choice'])
        fields.append(dict(variant=v, stored=len(records), exits_two=two, exits_more=more,
            with_choice=len(chosen), via_last=latest,
            via_last_pct=round(100*latest/len(chosen),2) if chosen else '',
            records_replaced=int(budget['emitted'])-int(r['rejected'])-len(records),
            choice_downgraded=r['downgraded'], invalid_evidence=r['unsupported']))
    write(dest/'fields.csv',fields)
    write(dest/'paired_500.csv',list(tasks.values()))
    locations(dest.resolve())
    by_position = {r['variant']:r for r in read(dest/'location_totals.csv')}
    for v in summary:
        assert by_position[v]['records'] == summary[v]['stored']
    historical = {r['variant']:r for r in read(AJ/'final'/'location_totals.csv')}
    for old, name in [('AJ','AJ'), ('T 读写','T')]:
        assert all(historical[old][field]==by_position[name][field] for field in ('records','positions','spaced'))
    marks = {r['variant']:r for r in read(dest/'locations.csv') if r['panel']=='test'}
    lines = ['# 详细岔路候选的同轨对照','',
       '每个候选都跑了相同的 500 条录制。原导航与所有回放的 SR 均为 315/500（63.0%），含失败的平均 SPL 均为 0.559249。全程检出不低于 144/185 即符合约束。全程及拟停前检出、误报的分母分别为 185 和 315，均按轨迹计。每轮生成量按 3,864 次首次及普通监督计算，不含 STOP 复核。','',
       '|版本|符合约束|全程检出|误报|拟停前检出|拟停前误报|有记录 /500|每条平均|同位置合并后每条|填过选路的轨迹|首次报警前已有记录 / 检出|平均输出 token|',
       '|---|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    more = ['','## 已保存的记录和抽样窗口','',
       '同一个 at 只统计最后一次写入。位置合并沿用 AJ 的三维坐标 1 毫米容差，原始存档不变。抽样窗口沿用此前 412 条组的固定标注。每个有明确岔路的窗口只要一条记录在标注帧段内就算命中，无路口窗口统计是否出现任一记录，另有 33 个不确定窗口未列入。这里检验存档位置，支路内容及通过证据另看抽查。','',
       '|版本|记录|有选路|没填选路|与此前位置相同|标注路口命中 /43|无路口但记录 /20|','|---|---:|---:|---:|---:|---:|---:|']
    for b in cost:
        v = b['variant']
        r = summary[v]
        p = by_position[v]
        m = marks[v]
        q = v if v not in plans else '['+v+'](candidate_'+v+'.json)'
        tag = '是' if int(r['within_5pp']) else '否'
        tp = int(r['alarm_tp'])
        fp = int(r['alarm_fp'])
        picked = int(r['choice'])
        n = int(r['stored'])
        ct = r['choice_tasks'] if v!='AJ' else '—'
        lines.append(f"|{q}|{tag}|{tp}（{tp/185:.1%}）|{fp}（{fp/315:.1%}）|{r['early_tp']}|{r['early_fp']}|{r['coverage']}|{n/500:.2f}|{int(p['positions'])/500:.2f}|{ct}|{b['before']}/{tp}|{float(b['mean_output']):.1f}|")
        values = f'{picked}|{n-picked}' if v!='AJ' else '—|—'
        more.append(f"|{v}|{n}|{values}|{n-int(p['positions'])}|{m['located']}|{m['marked_negative']}|")
    (dest/'comparison.md').write_text('\n'.join(lines+more)+'\n')
if __name__ == '__main__':
    run()
