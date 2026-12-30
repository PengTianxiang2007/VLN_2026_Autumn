"""Audit the causal interface on saved prefixes without any model request."""
from common import ROOT, OUT, read
from core.evo_recovery.alarm_review import AlarmReview

checked=0
for item in read(OUT/'manifest.json')['entries']:
    if 'frame' not in item:
        continue
    snap=read(OUT/'snapshots'/(item['tag']+'.json'))
    t=snap['frame']
    def image(i):
        assert 0<=i<=t
        return ROOT/item['capture']/f'{i:04d}.png'
    r=AlarmReview(snap,image)
    state,pics=r.initial()
    assert set(r.seen)==set(r.forks)|{t} and all(p.is_file() for _,p in pics)
    assert 'capture' not in state['memory'] and 'success' not in state
    for at in r.forks:
        r.dispatch('inspect_fork',dict(at=at))
    for g in range(1,len(r.progress['goals'])+1):
        r.dispatch('inspect_progress',dict(goal=g))
    for w in r.rows:
        r.dispatch('inspect_review',dict(end=w['end'],approach=False))
        if 'approach_views' in w:
            r.dispatch('inspect_review',dict(end=w['end'],approach=True))
    r.dispatch('observe_history',dict(start=0,end=t,frames=[]))
    for args in [dict(start=-1,end=-1,frames=[t+1]),dict(start=0,end=t+1,frames=[])]:
        try:r.dispatch('observe_history',args)
        except ValueError:pass
        else:raise AssertionError('Accepted future frame')
    checked+=1
print('Verified first-alarm input, four read tools and future-frame rejection:',checked)
