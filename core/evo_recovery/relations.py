"""Prefix-only retrieval over a RouteMemory, for deviation checks and later recovery.

The reader also accepts an archived memory. Never consult the final clause
states, the future exits of an older visit, or counters outside the prefix.
"""
from itertools import groupby
from .spatial import terms


def compress_actions(actions):
    return ' '.join('FLR'[action-1]+str(len(list(run))) for action,run in groupby(actions))


def evidence(memory,row,actions):
    t=row['t']
    if len(actions)!=t or any(a not in (1,2,3) for a in actions):raise ValueError('invalid prefix')
    visits=[v for v in memory['visits'] if v['frame']<=t]
    windows=[w for w in memory['windows'] if w['t']<=t]
    if visits[-1]['frame']!=t or windows[-1]['t']!=t:raise ValueError('out of sync')
    here=visits[-1]
    by_time={v['frame']:v for v in visits}
    progress=row['anchor']
    # Only the text and ordered dependencies are immutable across time.
    clauses=memory['clauses']
    active=row['active']
    target=clauses[active]
    goal=next((c for c in reversed(clauses) if terms(c['span'])),clauses[-1])
    goal_terms=set(terms(goal['span']))
    focus=set(terms(target['span']))
    prev=[w for w in windows[:-1] if w['t']>=progress]
    hist=[w for w in windows[:-1] if set(w['labels'])&goal_terms]
    earlier=hist[-1] if hist else None
    sightings=[w for w in prev if set(w['labels'])&focus]
    now=set(windows[-1]['labels'])
    last=earlier['t'] if earlier else None
    since=here['advanced']-earlier['advanced'] if earlier else 0
    # A caption covering an earlier window nominates an area for inspection.
    # It does not establish that a destination was reached or a door crossed.
    left=bool(earlier and not now&goal_terms and since>=5 and earlier['place']!=here['place_id'])
    changes=[e for e in memory['updates'] if e['t']<=t and e['id']==active]
    conflicts=[c for c in changes if c['after']=='disputed' and c['t']>=progress]
    first=conflicts[0]['t'] if conflicts else None
    advancing=[e for e in memory['edges'] if e['state']=='traversed' and e['evidence'][-1]<=t]
    # A changing visit ID or nominal turn never certifies forward movement.
    # Defer use of an outgoing edge until its arrival view has been observed.
    advancing=[e for e in advancing if e['to_visit']<len(visits)]
    fresh=[e for e in advancing if first is not None and e['evidence'][0]>first]
    events=[e for e in memory['events'] if e['kind']=='revisit' and e['t']<=t and t-e['t']<=16]
    back=events[-1] if events else None
    repeats=bool(back and not row['allow_return'])
    changes_after=[x for x in memory['transitions'] if progress<x['window'][1]<=t and x['status']=='possible']
    picks=[]
    def add(*frames):
        for f in frames:
            if f is not None and 0<=f<=t and f not in picks and len(picks)<8:picks.append(f)
    add(t)
    if back:add(back['frame'],back['t'])
    add(progress)
    if row['stop'] or left:add(last)
    if row['turn']:add(*row['turn'])
    if first is not None:add(first)
    if changes_after:add(*changes_after[-1]['window'])
    if sightings:add(sightings[-1]['t'])
    # Include a view on the approach, not a row of nearly identical STOP views.
    if row['stop']:
        forwards=[i for i,a in enumerate(actions) if a==1]
        if len(forwards)>=5:add(forwards[-5])
    for edge in reversed(advancing[-2:]):add(visits[edge['from_visit']]['frame'])
    add(0)
    while len(picks)<min(8,t+1):
        options=sorted(set(by_time)-set(picks)) or sorted(set(range(t+1))-set(picks))
        if not options:break
        add(max(options,key=lambda f:min(abs(f-j) for j in picks)))
    clock=[w['t'] for w in windows if w['t']>=progress]
    recent=[]
    for w in reversed(windows):
        if w['t']<progress or w['active']!=active or w['status']!='disputed' or not w['base']:break
        recent.append(w)
    return dict(frames=sorted(picks),focus=target['span'],goal=goal['span'],goal_terms=sorted(goal_terms),
                focus_relations=target['relation'],goal_candidate=last,left=left,advanced_since_goal=since,
                same_goal_label=bool(goal_terms&now),anchor=progress,
                first_conflict=first,conflict_windows=len(set(c['t'] for c in conflicts)),
                distinct_places=len({x['place'] for x in recent}),
                conflict_travel=len({f for e in fresh for f in e['evidence']}),
                repeated_visits=len(recent),confirmed_revisit=repeats,
                revisit_pair=[back['frame'],back['t']] if back else [],
                candidate_transition=changes_after[-1]['window'] if changes_after else [],
                held_windows=len(clock),turns=row['turns'],stop=row['stop'])


def render(memory,info,actions,uniform=False):
    """A common image count. Only the memory arm uses adaptive views and hints."""
    t=len(actions)
    count=len(info['frames'])
    if uniform:
        ids=[round(t*i/(count-1)) for i in range(count)] if count>1 else [t]
        return ids,'Chronological front views. The last view is current.'
    ids=info['frames']
    visits={v['frame']:v for v in memory['visits'] if v['frame']<=t}
    lines=['Fallible memory index. F is attempted forward, L/R are turns. '
           'Viewpoint IDs can change within a room. No measured distances.']
    last=0
    for f in ids:
        desc=compress_actions(actions[last:f])
        v=visits.get(f)
        loc=f"place {v['place_id']} visit {v['visit_id']}" if v else 'on approach'
        tags=[]
        if f==info['anchor'] and f:tags.append('last progress report')
        if f==info['goal_candidate']:tags.append('possible target cue nearby')
        if f in info['revisit_pair']:tags.append('possible return')
        if f in info['candidate_transition']:tags.append('possible passage')
        if f==t:tags.append('current')
        lines.append(f"{f} {loc} {desc or 'start'} "+', '.join(tags))
        last=f
    lines.append('Possible active instruction (may lag behind): '+info['focus'])
    if info['goal']!=info['focus']:lines.append('Last landmark requirement: '+info['goal'])
    return ids,'\n'.join(lines)
