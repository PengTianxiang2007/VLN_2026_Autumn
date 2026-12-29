"""Pair the first OFF_ROUTE segment with final native scores for the same 100 episodes."""
import json, csv, collections
from pathlib import Path

here=Path(__file__).resolve().parent
root=here.parents[3]
out=root/'outputs'/here.relative_to(root/'experiments')
base=root/'outputs/reproduction/asenavln_opennav100/run_20261212_01'
ref=root/'outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/round_6'
rows=list(map(json.loads,(base/'result.json').read_text().splitlines()))
stats=collections.Counter()
items=[]
for r in sorted(rows,key=lambda r:int(r['episode_id'])):
    eid=str(r['episode_id'])
    directory=out/eid
    done=directory/'done.json'
    if not done.exists():continue
    v=json.loads(done.read_bytes())
    assert str(v['episode_id'])==eid and r['seed']==v['seed']==100 and v['success']==r['success']
    verdicts=[e for e in map(json.loads,(directory/v['attempt']/'qwen_supervision/events.jsonl').read_text().splitlines()) if e['kind']=='verdict']
    last=verdicts[-1]
    assert (last['deviated']==bool(v['alarm']) and (v['B']==last['B'] if v['alarm'] else last['B']==r['frames']-1))
    old=json.loads((ref/f'episode-{eid}'/'score.json').read_bytes())
    previous=bool(old['interventions'])
    label='成功' if v['success'] else '失败'
    kind=('终止节点' if v['terminal_only'] else '末窗内较早节点' if last['window_end']==r['frames']-1 else '较早窗口') if v['alarm'] else '未报警'
    stats[label,kind]+=1
    if bool(v['alarm'])!=previous:print('changed vs R6',eid,previous,'->',v['alarm'])
    items.append([eid,v['scene'],v['seed'],label,round(v['spl'],6),v['frames'],'是' if v['alarm'] else '否',v['A'],v['B'],last['window_end'] if v['alarm'] else '',kind,'是' if previous else '否',r['episode_instruction']])
print(len(items),stats)
if len(items)==100:
    with (out/'OpenNav100_ASENA_alarms.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['任务ID','场景','导航种子','ASENA原版结果','原版SPL','帧数','本次是否报警','首次偏航区间起点A','首次偏航区间终点B','报警窗口末帧','首次报警位置','此前Sol第6轮是否接管','原始指令'])
        w.writerows(items)
    for label in ['失败','成功']:
        for alarm in ['是','否']:
            print(label,alarm,[x[0] for x in items if x[3]==label and x[6]==alarm])
