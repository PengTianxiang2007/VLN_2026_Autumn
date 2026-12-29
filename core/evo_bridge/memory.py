"""Only the current unambiguous instruction can license a cut or a rewind."""
import re
from core.evo_handoff.recovery import retrace,visual_gap

WORD=re.compile(r'[a-zA-Z0-9]+')
RECOVERY=re.compile(r'^\s*(?:Recovering|Recovring)\s*[:：]\s*',re.I)


def locate(instruction,sub):
    """Return the zero-based start word and raw suffix. No fuzzy matching."""
    target=RECOVERY.sub('',sub).strip()
    words=WORD.findall(target.lower())
    if not words or target.upper()=='[STOP]':return None,instruction
    matches=list(WORD.finditer(instruction))
    source=[m.group().lower() for m in matches]
    hits=[i for i in range(len(source)) if source[i:i+len(words)]==words]
    if len(hits)!=1:return None,instruction
    at=hits[0]
    return at,(instruction[matches[at].start():] if at else instruction)


def anchor(trace,actions,checks):
    """The start of this same active sub-instruction, inside the executable history."""
    t=trace.frame
    assert len(actions)==checks[-1]['t']==t and checks[-1]['alarm']
    at=checks[-1]['word']
    if at is None:return None
    options=[]
    for r in reversed(checks[:-1]):
        if r['alarm'] or r['word']!=at or t-r['t']>64 or r['t']<=0:break
        options.append(r['t'])
    if not options:return None
    blocked={i for i in range(min(options),t)
             if actions[i]=='forward' and visual_gap(trace,i,i+1)<.5}
    for b in reversed(options):
        movement=retrace(actions,b,blocked)
        if 'forward' in movement and len(movement)<=min(52,trace.left-1):
            return dict(frame=b,actions=movement)
    return None


def feedback(word,records,moved):
    if len(records)<2:return 'unknown'
    recent=records[-2:]
    if all(q['alarm'] for q in recent):return 'relapse'
    if word is None or not moved:return 'unknown'
    if all(not q['alarm'] and q['word'] is not None and q['word']>word for q in recent):
        return 'progress'
    return 'unknown'
