"""Compare identical first-alarm snapshots. Use only matched direct requests for timing."""
from collections import Counter
from statistics import mean, median
from verdict_report import HERE, OUT, read, save, load_line

PREVIOUS = HERE.with_name('run_20261229_opennav100_mdw_direct15_01')


def read_trial(root, tag):
    directory = root/'episodes'/tag
    d = read(directory/'decision.json')
    records = load_line(directory/d['trial']/'usage.jsonl')
    assert d['status']=='reviewed' and len(records)==d['calls']
    usage = [r['usage'] for r in records]
    return dict(snapshot=d['snapshot'],verdict=d['result']['verdict'],seconds=d['seconds'],
                calls=len(records),input_tokens=sum(u['input_tokens'] for u in usage),
                output_tokens=sum(u['output_tokens'] for u in usage),
                final_output_tokens=usage[-1]['output_tokens'])


def averages(records):
    return dict(n=len(records),median_seconds=round(median(r['seconds'] for r in records),3),
                **{k:round(mean(r[k] for r in records),3) for k in
                   ['seconds','calls','input_tokens','output_tokens','final_output_tokens']})


def main():
    old, new = read(PREVIOUS/'launch.json'), read(HERE/'launch.json')
    state = read(OUT/'status.json')
    assert state['phase']=='complete' and old['manifest']==new['manifest']
    assert set(old['pending'])|set(old['reused'])==set(new['pending'])
    assert len(new['pending'])==121 and not new['reused']
    detailed, simple, transitions = [], [], Counter()
    for tag in new['pending']:
        a = read_trial(OUT.with_name(PREVIOUS.name),tag)
        b = read_trial(OUT,tag)
        assert a['snapshot']==b['snapshot']
        detailed.append(a)
        simple.append(b)
        transitions[a['verdict']+' -> '+b['verdict']] += 1
    direct = set(old['pending'])
    def subset(records):
        return averages([r for tag,r in zip(new['pending'],records) if tag in direct])
    failures = list((OUT/'episodes').glob('*/try-*/failure.json'))
    partial = [r['usage'] for f in failures for r in load_line(f.parent/'usage.jsonl')]
    overhead = dict(errors=dict(Counter(read(f)['reason'] for f in failures)),
                    summed_worker_seconds=round(sum(read(f)['seconds'] for f in failures),3),
                    recorded_responses=len(partial),
                    input_tokens=sum(r['input_tokens'] for r in partial),
                    output_tokens=sum(r['output_tokens'] for r in partial))
    data = dict(seconds=state['elapsed'],transitions=dict(transitions),incomplete_attempts=overhead,
                all_verdict_only=averages(simple),
                matched_direct=dict(detailed=subset(detailed),verdict_only=subset(simple)))
    save(HERE/'comparison.json',data)
    print(data)


if __name__ == '__main__':
    main()
