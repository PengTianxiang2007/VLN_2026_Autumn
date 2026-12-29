"""OFFLINE ONLY. Audit RGB motion and loop closure decisions against saved camera positions."""
import json,math,sys
from collections import Counter
from context_queries import stream,ROOT,cohort
from analysis_io import save


def audit(group):
    counts=Counter()
    closures=[]
    for k,c,m,rows in stream(group):
        base=ROOT/c['capture']
        raw=base/ 'trace.jsonl'
        if not raw.exists():raw=base.parent/'trace.jsonl'
        pose=[json.loads(s)['pose'] for s in raw.read_text().splitlines()]
        points=[p.get('position',p.get('xyz')) for p in pose]
        assert len(points)>=len(m['frames'])
        counts['trajectories']+=1
        counts['views']+=len(m['visits'])
        counts['places']+=len(m['places'])
        counts['clauses']+=len(m['clauses'])
        counts['seen_exits']+=sum(e['state']=='seen' for e in m['edges'])
        counts['traversed_edges']+=sum(e['state']=='traversed' for e in m['edges'])
        counts['caption_candidates']+=len(m['transitions'])
        counts['clauses_reopened']+=sum(x['before']=='confirmed' and x['after']=='disputed' for x in m['updates'])
        counts['conflict_to_confirmed']+=sum(x['before']=='disputed' and x['after']=='confirmed' for x in m['updates'])
        for e in m['frames'][1:]:
            if e['executed']!='forward':continue
            t=e['frame']
            length=math.dist(points[t],points[t-1])
            counts['forward']+=1
            counts['actual_advance']+=length>=.05
            counts[e['motion']]+=1
            counts[e['motion']+'_moved']+=length>=.05
        for kind in ['revisit','ambiguous_place','blocked']:
            counts['with_'+kind]+=any(e['kind']==kind for e in m['events'])
        for e in m['events']:
            if e['kind']!='revisit':continue
            a,b=e['frame'],e['t']
            dist=math.dist(points[a],points[b])
            counts['closures']+=1
            counts['within_0.5m']+=dist<=.5
            counts['within_1m']+=dist<=1.
            excursion=max(math.dist(points[a],p) for p in points[a:b+1])
            counts['left_1m']+=excursion>=1.
            closures.append(dict(group=group,key=k,from_frame=a,to_frame=b,
                                 distance=round(dist,3),max_excursion=round(excursion,3)))
    if closures:save(cohort.HERE/f'closures_{group}.csv',closures)
    (cohort.HERE/f'geometry_{group}.json').write_text(json.dumps(dict(counts),indent=2))
    print(group,counts)

if __name__=='__main__':
    for g in sys.argv[1:]:audit(g)
