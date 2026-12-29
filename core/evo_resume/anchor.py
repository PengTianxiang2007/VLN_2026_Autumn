"""Return to a past low-risk observation. No metric position, depth or reference path."""
from core.evo_handoff.recovery import retrace,visual_gap


def select(trace,actions,checks):
    t=trace.frame
    assert len(actions)==t and checks[-1]['t']==t
    offered=[r['t'] for r in checks[:-1] if r['risk']<=0 and r['t']>0 and 0<t-r['t']<=64]
    if not offered:return None
    blocked={i for i in range(min(offered),t)
             if actions[i]=='forward' and visual_gap(trace,i,i+1)<.5}
    for b in offered:
        seq=retrace(actions,b,blocked)
        if 'forward' in seq and len(seq)<=min(52,trace.left-1):
            return dict(frame=b,actions=seq)
    return None
