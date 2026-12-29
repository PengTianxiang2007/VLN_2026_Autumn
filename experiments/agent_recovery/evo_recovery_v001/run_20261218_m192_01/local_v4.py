"""Post-run review only. A judge sees the same locked task in two independent clips."""
import argparse
from collections import Counter
from pathlib import Path
import json
import sys
from pairs import HERE, OUT, ROOT, events, paired, read, trace, write, EXPERTS

sys.path.insert(0, str(ROOT))
from core.evo_recovery import evaluation, structured
from core.evo_recovery.m192_client import LocalReader

RUBRIC = """Describe only the observed change between the active views, in at most 15 words.
The instruction and target.test describe an objective, not what happened. Ignore motives.
Decide whether the FULL target.test was physically satisfied or contradicted in this clip.
Use 'unknown' for uncertainty, a mere approach, turning, an attempted forward step, seeing
a doorway, or completing only part of a test. A room visible ahead is not a crossing.
Previous is fallible continuity context. Evidence comes from visible frames and real actions.
Choose only from the listed events. pass@i+j means the required crossing or arrival is
already visible at the end of forward step i and is still confirmed in frame j. fail@i+j
requires going into a clearly incompatible exit and still being there at j. State visible
landmarks supporting the change. Use the earliest established crossing in the active views.
If stopping is required wait for an actual STOP. stop_here@i requires all of the test including
a correct stop. stop_short@i requires a real, clearly premature or wrong stop.
Never infer a stop from standing still, a camera turn, a wall, or the end of the clip."""


def choices(data):
    """Only confirmed motion pairs or an actual stop. No turn can trigger a crossing."""
    available={'unknown':('unknown',[])}
    last=data['actions'][-1]['frame']
    for step in data['actions']:
        i=step['frame']
        if step['action']=='forward' and i<last:
            for outcome in ('pass','fail'):
                if outcome=='pass' and data['target']['kind']=='stop':
                    continue
                available[f'{outcome}@{i}+{last}']=(outcome,[i,last])
        elif step['action']=='stop':
            available[f'stop_here@{i}']=('pass',[i])
            available[f'stop_short@{i}']=('fail',[i])
    return available


def judge(client,clip,job,data,ids):
    options=choices(data)
    if len(options)==1:
        return dict(outcome='unknown',fact=data.get('previous') or 'No confirmable movement yet.')
    clip.frame=ids[-1]
    payload=dict(data,events=list(options))
    schema=structured.obj(fact=structured.TEXT,event=dict(enum=list(options)))
    reply=client(clip,job,ids,payload,RUBRIC,schema=schema,fixed_spacing=True)['answer']
    outcome,refs=options[reply['event']]
    return dict(outcome=outcome,fact=reply['fact'],at=refs[0] if refs else 0,evidence=refs)


def view(client, folder, d, log, instruction):
    rows=trace(events(folder))[1]
    clip=evaluation.BlindedClip(folder/'rgb',log)
    decision=dict(d,support=d['evidence'])
    def ask(job,data,ids,clip):
        return judge(client,clip,job,data,ids)
    return evaluation.attribute(decision,instruction,rows,ask,clip)


def audit(client, folder, baseline):
    r = read(folder/'result.json')
    decisions = [d for d in r['decisions'] if d['option'] != 'A']
    if not decisions:
        return []
    pair = paired(folder, baseline)
    prefix = pair['prefix_match'] == 1
    directory = OUT/'local-v4'/folder.parent.name/folder.name
    directory.mkdir(parents=True, exist_ok=True)
    output = []
    for seq, d in enumerate(decisions):
        if not d['target']:
            raise ValueError('A takeover must have a predeclared target')
        result = dict(run=folder.parent.name, expert=r['expert'], episode=r['episode_id'],
                      order=seq+1, frame=d['effective_at'], handoff=d['handoff_at'], option=d['option'],
                      kind=d['target']['kind'], goal=d['target']['span'], check=d['target']['check'],
                      prefix_ok=int(prefix) if not seq else '', reference='', reference_actor='',
                      reference_at='', reference_fact='')
        arms = [('current', folder, d)]
        if not seq and prefix:
            arms.append(('reference',baseline,dict(d, until=read(baseline/'result.json')['steps'])))
        for name, source, lock in arms:
            stem = directory/f'{seq+1}-{name}'
            saved = stem.with_suffix('.json')
            if not saved.exists():
                with stem.with_suffix('.jsonl').open('a') as log:
                    answer = view(client, source, lock, log, r['instruction'])
                with saved.open('x') as out:
                    json.dump(answer, out)
            answer = read(saved)
            result[name] = answer['outcome']
            for k in ('actor','at','fact'):
                result[name+'_'+k] = answer.get(k, '')
        output.append(result)
        print(folder.parent.name, folder.name, seq+1, result['kind'],
              result['reference'], result['current'], flush=True)
    return output


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('runs',nargs='+')
    ap.add_argument('--baseline',default='native,native-r2')
    ap.add_argument('--server',default='qwen-01')
    ap.add_argument('--save')
    args=ap.parse_args()
    out=[]
    with LocalReader(sys.executable, int((OUT/args.server/'port').read_text())) as client:
        for tag in args.runs:
            for expert in EXPERTS:
                for path in sorted((OUT/f'{tag}-{expert}').glob('episode-*/result.json')):
                    refs=[OUT/f'{b}-{expert}'/path.parent.name for b in args.baseline.split(',')]
                    base, = [f for f in refs if (f/'result.json').is_file()]
                    out.extend(audit(client, path.parent, base))
    for k in ('route', 'stop'):
        first = [r for r in out if r['order']==1 and r['kind']==k and r['prefix_ok']]
        print(k, 'first', Counter((r['reference'],r['current']) for r in first))
    if out and args.save:
        write(HERE/(args.save+'.csv'), out)
