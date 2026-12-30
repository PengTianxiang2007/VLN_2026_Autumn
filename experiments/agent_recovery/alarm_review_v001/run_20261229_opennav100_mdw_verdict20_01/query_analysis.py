"""Summarize logged image reads and replay a fixed first-turn selection without inference."""
from collections import Counter
import csv
import json
import re
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0, str(OUT/'source'))
sys.path.insert(1, str(ROOT))
from core.evo_recovery.alarm_review import AlarmReview, sample


def read(path):
    return json.loads(path.read_bytes())


def ids(labels):
    return {int(re.match(r'F(\d+)', label)[1]) for label in labels}


def serial(frames):
    return ' '.join(map(str, sorted(frames)))


def select(review, initial):
    """All selections use only the alarm-time memory, never the agent's subsequent requests."""
    row = review.rows[-1]
    frames = initial | set(row['views']) | set(review.progress['proof'])
    if row['stop']:
        frames.update(row.get('approach_views', []))
    else:
        frames.update(sample(0,review.frame,8))
        if review.forks:
            _, images = review.dispatch('inspect_fork', {'at':next(reversed(review.forks))})
            frames.update(ids(label for label,_ in images))
    return frames


def analyze(e):
    tag = e['tag']
    folder = OUT/'episodes'/tag
    decision = read(folder/'decision.json')
    trial = folder/decision['trial']
    snapshot = read(OUT/'snapshots'/(tag+'.json'))
    review = AlarmReview(snapshot, str)
    initial = ids(read(trial/'initial.json')['images'])
    assert initial == set(review.forks) | {review.frame}
    proof = set(review.progress['proof'])
    candidate = select(review,initial)
    seen, calls = set(initial), []
    kind = 'STOP' if e['stop'] else 'route'
    frame_count = len(initial)
    transmitted = 0
    for line in (trial/'context.jsonl').read_text().splitlines():
        record = json.loads(line)
        if 'tool' not in record:
            continue
        transmitted += frame_count
        name = record['tool']
        if name == 'submit_review':
            break
        frames = ids(record.get('images',[]))
        args = record['arguments']
        calls.append(dict(tag=tag,alarm_type=kind,alarm_frame=review.frame,query=len(calls)+1,
                          tool=name,arguments=json.dumps(args,separators=(',',':')),
                          returned=serial(frames),new_frames=serial(frames-seen),
                          proof_overlap=serial(frames&proof),new_proof=serial((frames-seen)&proof),
                          missing_from_candidate=serial(frames-candidate),error=record.get('error','')))
        seen.update(frames)
        frame_count += len(frames)
    assert len(calls)+1 == decision['calls'] and sorted(seen) == decision['seen']
    added = seen-initial
    close = {i+j for i in candidate for j in (-1,0,1)}
    row = dict(tag=tag,alarm_type=kind,alarm_frame=review.frame,reads=len(calls),
               initial=serial(initial),proof=serial(proof),new_frames=serial(added),
               new_proof=serial(added&proof),new_count=len(added),candidate=serial(candidate),
               candidate_count=len(candidate),transmitted=transmitted,exact=len(added&candidate),
               within_one=len(added&close),missing=serial(added-candidate))
    return row,calls


def main():
    cases,queries=[],[]
    for e in read(OUT/'manifest.json')['entries']:
        if 'frame' in e:
            case,calls = analyze(e)
            cases.append(case)
            queries.extend(calls)
    for records,filename in ((cases,'frame_coverage.csv'),(queries,'tool_queries.csv')):
        with (HERE/filename).open('w',encoding='utf-8-sig',newline='') as f:
            csvout = csv.DictWriter(f,fieldnames=list(records[0]))
            csvout.writeheader()
            csvout.writerows(records)
    print(len(cases),len(queries),Counter(r['tool'] for r in queries))
    print('per case', {k:mean(r[k] for r in cases) for k in ('transmitted','candidate_count')})
    print('extra', {k:sum(r[k] for r in cases) for k in ('new_count','exact','within_one')})
    print('proof added', sum(len(r['new_proof'].split()) for r in cases))
    print('fully covered',sum(r['reads']>0 and not r['missing'] for r in cases))


if __name__ == '__main__':
    main()
