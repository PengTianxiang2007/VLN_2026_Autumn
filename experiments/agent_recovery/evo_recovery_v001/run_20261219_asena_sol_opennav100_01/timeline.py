"""Check the order of actual M192 reviews, their memory entries and executed actions in scored V2 runs."""
from collections import Counter
from pathlib import Path
import json
from score import OUT, read, events, dump, write_csv


def audit(folder):
    result=read(folder/'result.json')
    memory=read(folder/'memory.json')
    frame=-1
    taken=0
    live=cap=external=0
    first='none'
    marks=[]
    problems=[]
    reviews=[]
    for event in events(folder):
        kind=event['kind']
        if kind=='observation':
            frame+=1
            if frame!=event['frame']:
                problems.append('nonconsecutive observation')
        elif kind=='review':
            if not frame==event['end']==event['observed_at']==event['decided_at']:
                problems.append('review outside current prefix')
            if event['alarm']:
                if first=='none':
                    first='stop' if event['stop'] else 'navigation'
                if event['during_recovery']:
                    external+=1
                elif taken>=3:
                    cap+=1
                else:
                    live+=1
            reviews.append({k:v for k,v in event.items() if k not in ('kind','seconds')})
            marks.append(str(frame)+('!' if event['alarm'] else '')+('S' if event['stop'] else ''))
        elif kind=='takeover':
            if frame!=event['frame'] or not reviews or not reviews[-1]['alarm']:
                problems.append('takeover without a live alarm')
            taken+=1
            marks.append(str(frame)+'T')
        elif kind=='decision':
            if event['handoff_at'] is not None:
                if frame!=event['handoff_at']:
                    problems.append('handoff outside current prefix')
                marks.append(str(frame)+'H')
    if live!=len(result['decisions']) or taken!=result['takeovers']:
        problems.append('controller count differs from the number of eligible alarms')
    if frame!=result['steps']:
        problems.append('wrong last frame')
    history=memory['spatiotemporal'] if 'spatiotemporal' in memory else memory['temporal']
    if reviews!=history:
        problems.append('review differs from final memory')
    if not reviews:
        problems.append('no recorded supervision')
    return dict(episode=result['episode_id'],seed=result['seed'],steps=frame,reviews=len(reviews),
                first_alarm_kind=first,raw_alarm_count=live+external+cap,controller_reviews=live,
                alarms_while_external=external,alarms_after_limit=cap,timeline=' '.join(marks),issues=' | '.join(problems))


def run():
    summary={}
    for name,run in [('streamvln',OUT.parent/'run_20261218_sol_opennav100_01'),('asenavln',OUT)]:
        cases=[audit(p.parent) for p in sorted((run/'episodes').glob('*/scored.json'))]
        if cases:
            write_csv(OUT/(name+'_timeline.csv'),cases)
        summary[name]=dict(n=len(cases),reviews=sum(r['reviews'] for r in cases),
                           issues=dict(Counter(r['issues'] for r in cases if r['issues'])))
    dump(OUT/'timeline.json',summary)
    print(json.dumps(summary))


if __name__=='__main__':
    run()
