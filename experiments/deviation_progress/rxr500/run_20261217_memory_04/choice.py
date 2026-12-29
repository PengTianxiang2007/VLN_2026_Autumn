"""M36: attach a possible requested exit to each visually recorded choice."""
from core.evo_recovery import structured,structured_replay
from forecast import FIELDS,CONTINUE

EXTRA = """
Keep separate what the camera actually did and what the instruction asked for. For each new or resolved fork first use the views to identify exits and the actual choice. Then put in expected the one-based exit required at this particular junction. Use 0 if the reference, orientation or correct exit is ambiguous or not shown. Do not copy the observed choice into expected by default. Check if the path is still following a previously rejected branch or has come back. Use current evidence to correct stale notes. A different visible route toward the same goal may still be appropriate."""

def schema(initial):
    branch=structured.obj(at=structured.INT,exits=structured.array(structured.TEXT),
                          choice=structured.INT,via=structured.INT,expected=structured.INT)
    fields={k:t for k,t in FIELDS.items() if initial or k!='cuts'}
    fields['forks']=structured.array(branch)
    return structured.obj(**fields)

def session(port,folder,log):
    readers=[structured_replay.qwen(port,folder,log,system=p+EXTRA,schema=schema(i))
             for i,p in enumerate((CONTINUE,structured.SYSTEM))]
    def ask(ids,data):
        x=readers['words' in data](ids,data)
        x=dict(x,forks=[dict(f,expected=f['expected'] if 1<=f['expected']<=len(f['exits']) else 0) for f in x['forks']])
        return x
    return ask
