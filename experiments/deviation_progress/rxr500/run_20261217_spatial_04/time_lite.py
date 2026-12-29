"""Measure the same 40 archived replays without a second model or live Qwen requests."""
import csv
from collections import Counter
from statistics import mean,median
from time import perf_counter
from PIL import Image
import numpy as np
from lite import HERE, BASE, ROOT, OUT, SupportedOnline, LocalViews, sources
from adapter import Responses
from admission import check
from analysis_io import save


class ClockedViews(LocalViews):
    def __init__(self, folder):
        super().__init__(folder)
        self.seconds = 0.0
        self.keys = 0

    def __call__(self, i, selected):
        start = perf_counter()
        result = super().__call__(i,selected)
        self.seconds += perf_counter() - start
        self.keys += int(selected)
        return result


def replay(reference, item, expected):
    group, key, expert = (reference[q] for q in ('group','key','expert'))
    history = sources.source(group,key)
    answers = Responses(group,key)
    folder = ROOT/item['capture']
    images = ClockedViews(folder)

    def thumbnail(i):
        assert 0 <= i <= answers.active
        with Image.open(folder/f'{i:04d}.png') as f:
            return np.asarray(f.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)

    budget = 500 if group=='open' or expert=='streamvln' else 200
    monitor = SupportedOnline(item['instruction'],expert,budget,'M12',answers.ask,answers.stage)
    first = None
    elapsed = 0.0
    for w in history['windows']:
        t = answers.active = images.end = w['end']
        started = perf_counter()
        d = monitor.advance(w,item['actions'][w['start']:t],images,thumbnail)
        elapsed += perf_counter() - started
        if d['alarm'] and first is None:
            first = d
            context = monitor.bank.handoff_context()
            assert context['at']==t and context['decision']['effective_at'] is None
            assert max(context['decision']['views'])==t
    assert expected['first']==(str(first['frame']) if first else '')
    assert expected['reason']==(first['reason'] if first else '')
    assert len(monitor.bank.frames)==int(reference['frames'])
    assert images.keys==int(reference['keyframes'])
    return dict(group=group,key=key,expert=expert,version='M12-lite',
                frames=len(monitor.bank.frames),keyframes=images.keys,windows=len(history['windows']),
                view_s=round(images.seconds,6),bank_s=round(elapsed-images.seconds,6),
                local_s=round(elapsed,6),old_local_s=reference['local_s'],
                calls=int(reference['Qwen_requests']),first=expected['first'])


def run():
    check()
    samples=list(csv.DictReader((BASE/'local_cost.csv').open()))
    cases,means=[],[]
    for group in ('open','E'):
        data=dict(sources.fronts(group))
        targets={x['key']:x for x in csv.DictReader((HERE/f'cases_{group}.csv').open())
                 if x['version']=='M12-lite'}
        for row in samples:
            if row['group']!=group:
                continue
            k=row['key']
            cases.append(replay(row,data[k],targets[k]))
            if len(cases)%5==0:
                print('matched',len(cases),flush=True)
        for expert in ('both','asena','streamvln'):
            rows=[x for x in cases if x['group']==group and expert in (x['expert'],'both')]
            result=dict(group=group,expert=expert,n=len(rows))
            for metric in ('windows','keyframes','calls','view_s','bank_s','local_s','old_local_s'):
                result[metric]=round(mean(float(r[metric]) for r in rows),6)
            result['median']=round(median(x['local_s'] for x in rows),6)
            result['p90']=round(float(np.quantile([x['local_s'] for x in rows],0.9)),6)
            means.append(result)
            if expert=='both':
                print(result,flush=True)
    assert len(cases)==40
    save(HERE/'local_cost.csv',cases)
    save(HERE/'local_means.csv',means)


if __name__=='__main__':
    run()
