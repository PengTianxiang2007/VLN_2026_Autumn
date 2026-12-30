"""Export paired scores and a separate in-progress snapshot. No evaluator imports."""
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
RAW=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
ASENA=HERE.parents[1]/'evo_recovery_v001/run_20261219_asena_sol_opennav100_01/paired.csv'


def read(path):
    return json.loads(path.read_bytes())


def table(path):
    if not path.exists():
        return []
    with path.open() as stream:
        return list(csv.DictReader(stream))


def snapshot():
    status=read(RAW/'status.json')
    prior={r['episode']:r for r in table(ASENA)}
    rows=[]
    now=time.time()
    stamp=datetime.fromtimestamp(now,timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    print(stamp,status['phase'],status['scored'],'/',status['total'])
    for k,s in status['groups'].items():
        run=HERE/k
        summary=read(run/'summary.json')
        ref=read(run/'native.json')
        seen=set()
        def identity(eid,phase):
            b=ref['episodes'][eid]
            v2=prior[eid] if k=='asena_open100' else {}
            if v2:
                assert int(v2['seed'])==100 and b['scene']==v2['scene'] and b['success']==int(v2['before'])
            return dict(截至北京时间=stamp,组别=k,任务ID=eid,seed=100,状态=phase,原版成功=b['success'],原版SPL=b['spl'],
                        历史ASENA_V2成功=v2.get('after','NA'),历史ASENA_V2_SPL=v2.get('spl','NA'))
        for r in table(run/'paired.csv'):
            eid=r['episode']
            assert eid not in seen and r['seed']=='100'
            seen.add(eid)
            d=RAW/k/'episodes'/eid
            earlier=[read(p) for p in sorted(d.glob('attempt-*/failure.json'))]
            elapsed=float(r['elapsed_s'])
            total=elapsed
            if earlier:
                total=read(d/'scored.json')['finished']-earlier[0]['start']
            rows.append(dict(identity(eid,'已评分'),当前成功=r['success'],当前SPL=r['spl'],总步数=r['steps'],
                             报警次数=r['alarms'],恢复序列=r['strategies'],接管次数=r['takeovers'],
                             每次接管步数=r['moves_each'],累计接管步数=r['moves'],
                             首次接管至评分或当前秒数=r['first_takeover_to_score_s'],本次运行秒数=r['elapsed_s'],
                             含中断总历时秒数=round(total,3),此前中断分段秒数=' '.join(str(round(e['end']-e['start'],3))for e in earlier),
                             Sol完全接管成功=r['sol_full_success'],Sol完全接管SPL=r['sol_full_spl'],
                             Sol完全接管步数=r['sol_full_moves'],Sol完全接管秒数=r['sol_full_s']))
        for a in summary['in_progress']:
            eid=a['episode']
            if eid in seen:continue
            d=RAW/k/'episodes'/eid
            p=max(d.glob('attempt-*'))
            moves=[]
            t0=None
            frame=0
            events=p/'events.jsonl'
            if events.exists():
                for line in events.read_bytes().splitlines():
                    try:v=json.loads(line)
                    except json.JSONDecodeError:continue
                    if v['kind']=='takeover':
                        if t0 is None:t0=v['seconds']
                        moves.append(0)
                    elif v['kind']=='observation':
                        frame=v['frame']
                        if v.get('actor')=='external' and moves:moves[-1]+=1
            elapsed=now-a['start']
            earlier=[read(f)for f in sorted(d.glob('attempt-*/failure.json'))]
            rows.append(dict(identity(eid,'进行中'),总步数=frame,接管次数=len(moves),每次接管步数=' '.join(map(str,moves)),
                             累计接管步数=sum(moves),首次接管至评分或当前秒数='' if t0 is None else round(elapsed-t0,2),
                             本次运行秒数=round(elapsed,2),含中断总历时秒数=round(now-earlier[0]['start'],2)if earlier else round(elapsed,2),
                             此前中断分段秒数=' '.join(str(round(e['end']-e['start'],3))for e in earlier),
                             Sol完全接管成功='NA',Sol完全接管SPL='NA',Sol完全接管步数='NA',Sol完全接管秒数='NA'))
        print(k,len(seen),s['total'],len(s['active']),'workers',
              [(summary[p]['success'],summary[p]['spl'])for p in ('baseline','recovery')],
              'rescued',summary['rescued'],'harmed',summary['harmed'],'interruptions',len(summary['technical_interruptions']))
    return rows


if __name__=='__main__':
    rows=snapshot()
    if len(sys.argv)>1 and rows:
        with Path(sys.argv[1]).open('w',encoding='utf-8-sig',newline='')as stream:
            w=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(col for row in rows for col in row)))
            w.writeheader()
            w.writerows(rows)
