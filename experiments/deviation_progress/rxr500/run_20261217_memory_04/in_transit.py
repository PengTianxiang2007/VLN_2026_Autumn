"""M42. The original STOP test is intentionally absent while the expert is walking."""
from core.evo_recovery import structured,structured_replay
from forecast import CONTINUE,FIELDS

def transit_only(text):
    lines=[l for l in text.splitlines() if not l.startswith('At proposed STOP')]
    old='When you arrive include the travel goals and final stop goal.'
    prefix='This review is mid-walk. The expert has NOT proposed STOP. Assess only the prefix already travelled.'
    return prefix+'\n'+'\n'.join(lines).replace(old,'Do not require completion of the final stopping condition during travel. An upcoming turn or an unfinished goal is not a violation.')

def session(port,folder,log):
    readers=[]
    for first,text in enumerate((CONTINUE,structured.SYSTEM)):
        schema=structured.obj(**{k:v for k,v in FIELDS.items() if first or k!='cuts'})
        readers.append(structured_replay.qwen(port,folder,log,system=transit_only(text),schema=schema))
    return lambda ids,data:readers['words' in data](ids,data)
