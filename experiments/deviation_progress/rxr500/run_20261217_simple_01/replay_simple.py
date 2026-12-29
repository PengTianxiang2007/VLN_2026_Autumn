"""Replay archived answers for the unmodified default supervisor. No inference."""
import csv
import json
import sys

from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs/deviation_progress/rxr500'
sys.path[:0] = [str(ROOT), str(HERE.with_name('run_20261217_spatial_01'))]
import sources
from probe import WHOLE
from trail import TRACK
from core.evo_recovery import simple


def replay(folder, key, case):
    events = {(e['job'], e['end']): e
              for e in sources.events(folder/'binary'/(key+'.jsonl')) if 'error' not in e}

    def ask(instruction, ids, prompt, context):
        assert instruction == case['instruction']
        job = {TRACK:'track', WHOLE:'global'}[prompt]
        e = events[job, ids[-1]]
        assert e['context'] == context and e['ids'] == ids
        return round(e['lp'].get('No', e['floor']) - e['lp'].get('Yes', e['floor']), 5)

    memory = dict(instruction=case['instruction'], timeline=[])
    return list(simple.monitor(memory, case['actions'], ask))


def save(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows):
    for group in ['open', 'D', 'E', 'RxR', 'total']:
        for expert in ['both', 'asena', 'streamvln']:
            batch = [r for r in rows if (group in ('total', r['group']) or
                     group == 'RxR' and r['group'] in ('D','E')) and expert in ('both',r['expert'])]
            result = dict(group=group, expert=expert, n=len(batch),
                          spl=round(mean(r['spl'] for r in batch),6),
                          calls=round(mean(r['calls'] for r in batch),3),
                          old_calls=round(mean(r['old_calls'] for r in batch),3))
            for s, kind in enumerate(('fail','success')):
                a = [r for r in batch if r['success']==s]
                result[kind] = len(a)
                for metric in ('alarm','early','old_alarm','old_early','only_new','only_old'):
                    result[metric+'_'+kind] = sum(x[metric] for x in a)
            yield result


def main():
    dest = OUT / HERE.name
    dest.mkdir(exist_ok=True)
    predictions = {}
    for group, count in [('open',200),('D',300),('E',300)]:
        cases = list(sources.fronts(group))
        assert len(cases) == count
        for key,c in cases:
            rows = replay(sources.DATA[group],key,c)
            first = next((r for r in rows if r['alarm']), None)
            predictions[group,key] = dict(first=first['end'] if first else '',
                reason=first['reason'] if first else '', alarm=int(bool(first)),
                early=int(bool(first and not first['stop'])), windows=len(rows),
                calls=len(rows))
        print(group, count, flush=True)
    assert len(predictions) == 800
    labels = {(r['group'],r['key']):r for r in csv.DictReader(
            (OUT/'run_20261217_flow_01/pairs.csv').open()) if r['mode']=='diff'}
    old_calls = {(g,r['key']):int(r['requests']) for g in ['open','D','E']
                 for r in csv.DictReader((HERE.with_name('run_20261217_spatial_04')/f'cases_{g}.csv').open())
                 if r['version']=='M13-lite'}
    scores = []
    for (g,k),x in predictions.items():
        r = labels[g,k]
        old = int(r['alarm'])
        scores.append(dict(group=g,key=k,expert=r['expert'],success=int(r['success']),
            spl=float(r['spl']),old_calls=old_calls[g,k],**x,old_alarm=old,old_early=int(r['early']),
            only_new=int(x['alarm']>old),only_old=int(x['alarm']<old)))
    save(dest/'pairs.csv', scores)
    save(dest/'summary.csv', list(summarize(scores)))


if __name__ == '__main__':
    main()
