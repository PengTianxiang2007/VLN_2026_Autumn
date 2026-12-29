"""Offline: first continuing M192 judgment after each intervention. A new alarm is not a failure label."""
import json
import sys
from study import read,events,ids_for,source,write_csv

def rows(tag):
    assert tag in ('t1_pilot','t2_pilot','t3_pilot')
    root=source(tag)
    for key in ids_for('pilot'):
        folder=root/'episodes'/('episode-'+key)
        if not (folder/'scored.json').exists():
            continue
        data=read(folder/'result.json')
        reviews=[e for e in events(folder) if e['kind']=='review' and not e['during_recovery']]
        for n,d in enumerate(data['decisions'],1):
            a=d['effective_at']
            b=d['handoff_at'] if d['handoff_at'] is not None else a
            after=next((e for e in reviews if e['end']>=b and e['end']>a),None)
            c=next(e for e in reviews if e['end']==a and e['alarm'])
            calls=[json.loads(x) for log in sorted((folder/f'alarm-{n:02d}').glob('try-*/context.jsonl'))
                             for x in log.read_text().splitlines()]
            results=[(x['tool'],x['result']) for x in calls if 'result' in x and not x['result'].get('message')]
            probes=[r for tool,r in results if tool=='probe' and r['frame']==a]
            yield dict(episode=key,step=a,stop=int(c['stop']),option=d['option']+d.get('handoff_option','') if d['option']=='E' else d['option'],
                      read_memory=int(any(k=='memory' for k,_ in results)),previews_before_move=len(probes),
                      moved=b-a,first_review_after=after['end'] if after else '',
                      alarm_again=int(after['alarm']) if after else '',final_success=data['success'])

if __name__=='__main__':
    tag=sys.argv[1]
    items=list(rows(tag))
    write_csv(source(tag)/'first_review.csv',items)
    for k in ['A','C','EC']:
        part=[e for e in items if e['option']==k]
        print(k,len(part),'next alarm count',sum(e['alarm_again']==1 for e in part),
              'no further review',sum(e['alarm_again']=='' for e in part),
              'on stop',sum(e['stop'] for e in part),'moves',sum(e['moved'] for e in part))
