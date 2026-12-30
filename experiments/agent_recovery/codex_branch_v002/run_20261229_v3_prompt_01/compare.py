"""Pair only formally scored trials. Do not import into the runtime agent."""
from pathlib import Path
from collections import Counter, defaultdict
from statistics import mean, median
import argparse
import csv
import json
import time

N = Path(__file__).resolve().parent
E = N.parents[1]
ROOT = E.parents[1]
Q = ROOT / 'outputs' / N.relative_to(ROOT / 'experiments')
C = E / 'codex_branch_v001/run_20261229_stream_three_01'
D = ROOT / 'outputs' / C.relative_to(ROOT / 'experiments')
T = E / 'evo_recovery_v001/run_20261219_stream_three_full_01'


def read(p):
    return json.loads(p.read_bytes())


def lines(p):
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def table(p):
    with (p/'paired.csv').open() as f:
        data = list(csv.DictReader(f))
    result = {x['episode']:x for x in data}
    assert len(data) == len(result) and all(x['seed']=='100' for x in data)
    return result


def detail(name, v, t2, hist):
    base = N/name
    out = Q/name
    ids = (base/'episodes.txt').read_text().split()
    scored = table(base) if (base/'paired.csv').is_file() else {}
    assert scored.keys() <= set(ids)
    rows = {}
    for eid, x in scored.items():
        folder = out/'episodes'/eid
        done = read(folder/'scored.json')
        now = done['result']
        ref = v[eid]
        h = t2[eid]
        hc = hist[eid]
        assert now['scene']==h['scene'] and now['seed']==100 and now['episode_id']==eid
        assert h['expert']==now['expert']=='streamvln' and h['before']==ref['before']==x['before']
        assert abs(float(ref['base_spl'])-float(x['base_spl']))<1e-6 and x['attempt']==done['attempt']
        row = dict(组别=name,任务ID=eid,seed=100,原版成功=int(x['before']),原版SPL=float(x['base_spl']),
                   T2成功=int(h['after']),T2SPL=float(h['spl']),T2接管次数=h['interventions'],
                   T2每次接管步数=h['external_each'],T2累计接管步数=h['external'],
                   T2首次接管至评分秒数=h['first_control_to_score_s'],T2整条耗时秒数=h['total_s'],
                   T2_02b成功=hc['t2_02b'][0],T2_02bSPL=hc['t2_02b'][1])
        for prefix, item in [('首轮V3',ref),('当前',x)]:
            row.update({prefix+'成功':int(item['success']),prefix+'SPL':float(item['spl']),
                        prefix+'接管次数':int(item['takeovers']),prefix+'每次接管步数':item['moves_each'],
                        prefix+'累计接管步数':int(item['moves']),prefix+'首次接管至评分秒数':item['first_takeover_to_score_s'],
                        prefix+'整条耗时秒数':item['elapsed_s'],prefix+'恢复方式':item['strategies']})
        attempt = folder/x['attempt']
        failed = [read(p) for p in sorted(folder.glob('attempt-*/failure.json'))]
        row['中断次数'] = len(failed)
        row['各次耗时秒数_末段为正式评分'] = ' '.join([str(round(z['end']-z['start'],3)) for z in failed]+[x['elapsed_s']])
        row['含等待总耗时秒数'] = round(done['finished'] - (failed[0]['start'] if failed else done['started']),3)
        row.update({k:x[k] for k in ('sol_full_success','sol_full_spl','sol_full_moves','sol_full_s')})
        alarms = [attempt/d['alarm'] for d in now['decisions']]
        row['复核结论'] = ' '.join(d['verdict'] for d in now['decisions'])
        row['各次复核独立图片数'] = ' '.join(str(len(read(a/'review.json')['frames'])) for a in alarms)
        turns = [t for a in alarms for t in lines(a/'turns.jsonl') if t['status']=='completed']
        for key,label in [('review','复核'),('select','选择'),('execute','执行')]:
            row[label+'各次耗时秒数'] = ' '.join(str(t['elapsed_s']) for t in turns if t['stage']==key)
            row[label+'各次工具数'] = ' '.join(str(t['calls']) for t in turns if t['stage']==key)
        row['实际服务档位'] = ' '.join(sorted({t['service_tier'] for t in turns}))
        row['外部动作数'] = now['external_moves']
        rows[eid] = row
    return rows


def summarize(rows):
    rows = list(rows)
    n = len(rows)
    if not n:
        return {'n':0}
    result = dict(n=n)
    for prefix in ['原版','T2','T2_02b','首轮V3','当前']:
        ok = sum(x[prefix+'成功'] for x in rows)
        result[prefix] = dict(success=ok, sr=round(ok/n,5), spl=round(mean(x[prefix+'SPL'] for x in rows),6))
    for prefix in ['原版','首轮V3']:
        result[prefix].update(gained=sum(x['当前成功']>x[prefix+'成功'] for x in rows),
                              lost=sum(x['当前成功']<x[prefix+'成功'] for x in rows))
    result['策略'] = dict(Counter(w for x in rows for w in x['当前恢复方式'].split()))
    result['触发任务'] = sum(bool(x['复核结论']) for x in rows)
    result['接管任务'] = sum(bool(x['当前接管次数']) for x in rows)
    result['动作'] = sum(x['外部动作数'] for x in rows)
    result['中断'] = sum(x['中断次数'] for x in rows)
    result['档位'] = sorted({w for x in rows for w in x['实际服务档位'].split()})
    for col in ['各次复核独立图片数','复核各次耗时秒数','复核各次工具数','选择各次耗时秒数','执行各次耗时秒数']:
        vals = [float(v) for x in rows for v in x[col].split()]
        if vals:
            result[col] = dict(n=len(vals),mean=round(mean(vals),2),median=round(median(vals),2))
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument('names', nargs='+')
    p.add_argument('--save', type=Path)
    p.add_argument('--split', action='store_true')
    p.add_argument('--combine', action='store_true')
    a = p.parse_args()
    hist = read(D/'overnight/history.json')
    v,t2 = table(C/'v3'),table(T)
    allrows = []
    for name in a.names:
        rows = detail(name,v,t2,hist)
        allrows.extend(rows.values())
        s = summarize(rows.values())
        print(name,json.dumps(s,ensure_ascii=False))
        if s['n'] == len((N/name/'episodes.txt').read_text().split()):
            result={'all':s}
            if a.split:
                for k in ('development','confirm'):
                    sub = summarize(rows[i] for i in (N/(k+'.txt')).read_text().split())
                    result[k]=sub
                    print(k,json.dumps(sub,ensure_ascii=False))
            (N/name/'comparison.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    if a.combine:
        assert len({r['任务ID'] for r in allrows})==len(allrows)
        print('combined',json.dumps(summarize(allrows),ensure_ascii=False))
    if a.save and allrows:
        with a.save.open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.DictWriter(f,fieldnames=list(allrows[0]))
            w.writeheader()
            w.writerows(allrows)


if __name__ == '__main__':
    main()
