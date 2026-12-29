"""Export Chinese tables from the development counts and independently reviewed readbacks."""
import json,csv
from pathlib import Path
d=Path(__file__).resolve().parent
def read_csv(p):
    with p.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def csv_dump(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def load(p): return json.loads(p.read_text())
metrics={r['variant']:r for r in read_csv(d/'reviewed_summary.csv')}
rows=[]
for x in read_csv(d/'development.csv'):
    v=x['版本']
    checked=metrics.get(v,{})
    def m(field): return checked.get(field, 0 if v=='original' else '')
    rows.append({'版本':v,'批次':x['批次'],'同批轨迹数':24,'非空轨迹':x['非空轨迹'],'有可核实岔路的轨迹':m('ok_trajectories'),
        '至少一条且全通过的轨迹':m('clean'),'有可核实岔路被原样回读的轨迹':m('ok_read_trajectories'),
        '最终岔路数':x['记录数(按at)'],'可核实岔路数':m('ok'),'可核实且已确定去向':m('confirmed_choice'),
        '原样回读条数':m('read'),'可核实且原样回读':m('ok_read'),'可核实且已确定去向并原样回读':m('confirmed_choice_read'),
        '失败检出(6条)':x['失败检出(共6)'],'成功报警(18条)':x['成功报警(共18)'],'SR':x['SR'],'平均SPL':x['平均SPL'],
        '说明':'未全核，复核结果留空' if v!='original' and v not in metrics else '无记录' if v=='original' else '已全核'})
    if int(x['非空轨迹'])>=16:assert v in metrics
csv_dump(d/'quality.csv',rows)
explain={'ok':'通过','no':'没有第二条通路或出口无依据','uncertain':'证据不足','early':'过早确认选路','wrong':'去向或地标错误','repeat':'同地重复'}
records=[]
for p in sorted(d.glob('dev*/*_readback.json')):
    arm=p.name.split('_')[0]
    for a in load(p):
        f=a['fork']
        records.append({'版本':arm,'轨迹':a['tag'],'起始帧':a['window'][0],'结束帧':a['window'][1],'岔路帧':f['at'],
            '出口原文': ' | '.join(f['exits']),'选路序号(0未决)':f['choice'],'选路证据帧':f['via'],'复核结果':explain[a['assessment']],
            '画面复核说明':a['note'],'后续原样回读次数':len(a['reads']),'原样回读所在窗口':'、'.join(str(x['start'])+'–'+str(x['end']) for x in a['reads'])})
csv_dump(d/'inspections.csv',records)
print(len(rows),len(records),sum(1 for a in records if a['复核结果']=='通过'))
