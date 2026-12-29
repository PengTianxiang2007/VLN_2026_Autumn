"""Single intervention. The generator sees only the first M192 escalation."""
from pathlib import Path
import sys, json, concurrent.futures
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from pairs import ROOT, OUT, EXPERTS
sys.path.insert(0,str(ROOT))
from core.evo_recovery.structured import TEXT, INT, obj
from core.evo_recovery.structured_replay import prediction

PROMPT="""The last view is current. Help a frozen robot navigator recover only from a clear mistake.
Read the original instruction. Use earlier views to identify the last place actually reached.
Proof and observations can be wrong. A proposed movement has not occurred. State in fact
one visible conflict with a required passage, direction or stopping point, or why none exists.
evidence is a displayed frame number supporting that fact.
Keep the existing plan (goal 0) for uncertainty, a detour already correcting itself,
or a reasonable stop near the destination. A turn by itself is not a crossing.
Otherwise give the 1-based number of the FIRST unfinished goal in goals.
bridge is a short instruction from the last camera to regain the route BEFORE that goal.
The system appends that goal and all later goals verbatim. Never repeat those actions.
Restore the required approach direction before a relative turn. If already aligned, use
an empty bridge. If no clear way back is visible or the goal cannot safely be resumed
from its beginning, choose goal 0. Do not guess unseen connections."""
SCHEMA=obj(fact=TEXT,evidence=INT,goal=INT,bridge=TEXT)

def commands(data,frames,answer):
    i=answer['goal']
    if answer['evidence'] not in frames or not 1<=i<=len(data['goals']):
        return {}
    # Require a literal suffix of the original. Preserve punctuation and stopping relation.
    tail=' '.join(data['goals'][i-1:]).strip()
    if not ' '.join(data['original'].split()).endswith(' '.join(tail.split())) or not tail:
        return {}
    b=answer['bridge'].strip().rstrip('.')
    return dict(H11=(b+'. ' if b else '')+tail,H12=tail)

def cases():
    for expert in EXPERTS:
        for ep in (HERE.parent/'development.txt').read_text().split():
            folder=OUT/('h9-full-'+expert)/('episode-'+ep)
            with (folder/'events.jsonl').open() as f:
                for line in f:
                    x=json.loads(line)
                    if x.get('job')=='review':
                        assert not x['data']['external_since_alarm']
                        yield expert,ep,folder,x
                        break
                    assert x['kind']!='takeover'

def generate(task):
    expert,ep,folder,x=task
    dst=OUT/'one_edit'/(expert+'-'+ep+'.json')
    if dst.exists():return
    ask=prediction(int(sys.argv[1]),folder/'rgb',PROMPT,schema=SCHEMA,fixed_spacing=True)
    reply=ask(x['frames'],x['data'])
    choices=commands(x['data'],x['frames'],reply['answer'])
    dst.write_text(json.dumps(dict(frame=x['frame'],expert=expert,episode=ep,choices=choices,reply=reply),indent=2))
    print(expert,ep,x['frame'],reply['answer']['goal'],list(choices),flush=True)

if __name__=='__main__':
    jobs=list(cases())
    print('First reviews',len(jobs))
    if sys.argv[1]!='--list':
        prediction(None,HERE,PROMPT,schema=SCHEMA,fixed_spacing=True)
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            list(pool.map(generate,jobs))
