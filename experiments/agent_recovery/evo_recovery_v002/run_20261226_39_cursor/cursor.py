"""Rewind position, visual context and the instruction pointer to one stored observation."""
from copy import deepcopy
from core.evo_recovery import ACTIONS
from core.evo_bridge.memory import locate
from core.evo_handoff.recovery import retrace
from core.evo_continuation.reentry import letters

CELLS=('same','different')


def rewind(instruction,actions,checks):
    """Earliest feasible normal record before the current warning. No ground truth."""
    if not checks or not checks[-1]['alarm']:return None
    t=len(actions)
    assert 'S' not in actions and checks[-1]['t']==t and not any(x['alarm'] for x in checks[:-1])
    current,alarm=locate(instruction,checks[-1]['sub'])
    assert current==checks[-1]['word']
    moves=[ACTIONS['SFLR'.index(a)] for a in actions]
    for rec in checks[:-1]:
        b=rec['t']
        if not (0<b<t and t-b<=64 and rec['valid'] and rec['word'] is not None):continue
        pos,stored=locate(instruction,rec['sub'])
        assert pos==rec['word']
        reverse=letters(retrace(moves,b)).rstrip('LR')
        if reverse and len(reverse)<=min(52,499-t):
            return dict(b=b,correction=reverse,b_word=pos,t_word=current,S=stored,T=alarm,
                        cell='same' if stored==alarm else 'different')
    return None


def empty():
    return {g:{a:[0,0] for a in ('A','S')} for g in CELLS}


def decision(bank,cell,k=2,index=None):
    if cell is None:return 'A'
    if k==0:return ('A','S')[index%2]
    (n,x),(m,y)=[bank[cell][a] for a in ('A','S')]
    sync=(min(n,m)>=2 and (y+1)*(n+2)>(x+1)*(m+2))
    if k==1 and index%3==2:sync=not sync
    return 'S' if sync else 'A'


def update(bank,exposures):
    after=deepcopy(bank)
    for cell,arm,completed in exposures:
        assert cell in CELLS and arm in ('A','S') and completed in (0,1)
        a=after[cell][arm]
        a[0]+=1
        a[1]+=int(completed)
    return after
