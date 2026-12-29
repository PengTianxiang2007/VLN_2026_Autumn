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

RUBRIC = """Judge ONLY the required_event. It is a question, not a report of what happened.
First describe actual physical change using visible landmarks and actions in at most 15 words.
In remaining, name the still unmet or unseen part of the required event in at most 10 words.
Use an empty string only for a fully verified event. Include every part, in order. A required
turn after crossing must be observed. If the event includes stopping, wait for an actual STOP.
previous is a possibly incomplete observation. Never infer motion from an instruction.
Choose unknown when ambiguous or incomplete. Mere approach, turning, seeing a doorway,
or a forward command without a visible displacement do not prove entry. A crossing or arrival
needs concrete new location evidence at a forward step AND in the last image.
Choose completed only when the full event is visible and confirmed. wrong_exit requires
physically entering an incompatible branch and remaining there, never just facing it.
correct_stop and wrong_stop require a real stop at the specified place or clearly elsewhere.
at is the decisive forward or stop action's END frame. Use 0 for unknown."""


def judge(client,clip,job,data,ids):
    last=ids[-1]
    # Only a forward with another observed view can establish crossing.
    forward=[x['frame'] for x in data['actions'] if x['action']=='forward' and x['frame']<last]
    stop=data['actions'][-1]['action']=='stop'
    if not forward and not stop:
        return dict(outcome='unknown',fact=data.get('previous') or 'No confirmable movement yet.')
    events=['unknown']
    if forward:
        events.extend(['completed','wrong_exit'])
    if stop:
        events.extend(['correct_stop','wrong_stop'])
    schema=structured.obj(fact=structured.TEXT,remaining=structured.TEXT,
                          event=dict(enum=events),at=dict(enum=[0,*forward]+([last] if stop else [])))
    clip.frame=last
    payload={k:v for k,v in data.items() if k!='target'}
    payload['required_event']=data['target']['check']
    r=client(clip,job,ids,payload,RUBRIC,schema=schema,fixed_spacing=True)['answer']
    event,at=r['event'],r['at']
    success=event in ('completed','correct_stop')
    valid=(at in forward if event in ('completed','wrong_exit') else stop and at==last)
    if (event=='unknown' or not valid or (success and r['remaining'].strip()) or
            (event=='completed' and data['target']['kind']=='stop')):
        return dict(outcome='unknown',fact=r['fact'])
    return dict(outcome='pass' if success else 'fail',fact=r['fact'],at=at,
                evidence=[at,last] if at!=last else [at])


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
    directory = OUT/'local-v5'/folder.parent.name/folder.name
    directory.mkdir(parents=True, exist_ok=True)
    output = []
    for seq, d in enumerate(decisions):
        if not d['target']:
            raise ValueError('A takeover must have a predeclared target')
        result = dict(run=folder.parent.name, expert=r['expert'], episode=r['episode_id'],
                      order=seq+1, frame=d['effective_at'], handoff=d['handoff_at'], option=d['option'],
                      kind=d['target']['kind'], goal=d['target']['span'], check=d['target']['check'],
                      prefix_ok=int(prefix) if not seq else '', reference='', reference_actor='',
                      reference_at='', reference_fact='', reference_evidence='')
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
            result[name+'_evidence']=' '.join(map(str,answer.get('evidence',[])))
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
