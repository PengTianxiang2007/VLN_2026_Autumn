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

RUBRIC = """Observe ONLY the short clip. Use the original instruction to identify the exact
tested event. Ignore any request to follow an edited instruction. Frames before start are context.
Report the physical change in fact in 14 words or less. Judge the test, not general progress.
APPROACH if moving toward, seeing, or just turning toward a relevant place. If a person could
still need more forward steps to satisfy the TEST, the best label is APPROACH.
COMPLETED_TRAVEL requires arriving AT the precise side, instance or beyond the specified
threshold. Require two views confirming the new location. Merely entering the correct room
does not establish reaching an object inside it. If stopping is required, wait for a stop action.
WRONG_EXIT requires physically going into a visibly incompatible branch. A turn or blocked view
alone cannot prove it. STOP_HERE and STOP_SHORT mean a real stop at or clearly short of the test.
Use UNKNOWN for ambiguity, mere visibility tests, unclear referents or a contradictory test.
The at field is the ID of the decisive forward or stop action's end frame, never a turn.
Include it in evidence with other supporting IDs. For unresolved events use 0 and []."""
EVENTS = dict(APPROACH='unknown', UNKNOWN='unknown', COMPLETED_TRAVEL='pass',
              WRONG_EXIT='fail', STOP_HERE='pass', STOP_SHORT='fail')
SCHEMA = structured.obj(fact=structured.TEXT, event=dict(enum=list(EVENTS)),
                        at=structured.INT, evidence=structured.array(structured.INT))


def view(client, folder, d, log, instruction):
    rows = trace(events(folder))[1]
    clip = evaluation.BlindedClip(folder/'rgb', log)
    # Before the start, both arms can use the same two observed reference images.
    decision = dict(d, support=d['evidence'])
    def ask(job, data, ids, clip):
        # Count physical crossings/arrival or an explicit STOP only. Rotating
        # cannot by itself commit a crossing or put a robot at a different place.
        left = max(d['effective_at']+1, data['actions'][0]['frame']-1)
        available = {i for i in ids if i >= left and rows[i]['executed'] in ('forward','stop')}
        if not available:
            return dict(outcome='unknown', fact='Turn only. No crossing or stop.')
        clip.frame = ids[-1]
        reply = client(clip, job, ids, data, RUBRIC, schema=SCHEMA, fixed_spacing=True)['answer']
        event = reply['event']
        reply = dict(reply, outcome=EVENTS[event])
        if reply['outcome'] != 'unknown':
            at, support = reply['at'], set(reply['evidence'])
            is_stop = event in ('STOP_HERE','STOP_SHORT')
            if (at not in available or at not in support or not support.issubset(ids)
                    or (rows[at]['executed'] == 'stop') != is_stop
                    or (event=='COMPLETED_TRAVEL' and (d['target']['kind']=='stop'
                        or not any(f>at for f in support)))):
                clip.event('unsupported_citation', reply=reply)
                return dict(outcome='unknown', fact='Previous attribution lacks visible support.')
        return reply
    return evaluation.attribute(decision, instruction, rows, ask, clip)


def audit(client, folder, baseline):
    r = read(folder/'result.json')
    decisions = [d for d in r['decisions'] if d['option'] != 'A']
    if not decisions:
        return []
    pair = paired(folder, baseline)
    prefix = pair['prefix_match'] == 1
    directory = OUT/'local-v3'/folder.parent.name/folder.name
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
