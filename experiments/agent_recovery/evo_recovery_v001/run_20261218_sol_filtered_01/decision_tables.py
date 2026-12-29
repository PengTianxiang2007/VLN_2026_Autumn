"""Export scored development episodes and the actual alternatives seen at each alarm."""
from collections import Counter
import json
from compare import episodes
from metrics import OUT, SCREEN, write_table


def decisions(path, episode, identity):
    """Only proposal events from the frozen expert count as trials. Ignore duplicate tool reads."""
    proposals, adopted, trial, index = {}, None, [], 0
    with (path/'events.jsonl').open() as f:
        actual = {r['frame']:r for r in map(json.loads, f) if r['kind']=='observation'}
    with (path/'events.jsonl').open() as f:
        for line in f:
            x = json.loads(line)
            if x['kind'] == 'proposal':
                proposals[x['plan']['proposal_id']] = x
                if x['option'].startswith('P'):
                    trial.append(x)
            elif x['kind'] == 'adopt':
                adopted = x['selected']['proposal_id']
            elif x['kind'] == 'decision':
                index += 1
                start = x['effective_at']
                end = x['evidence_end']
                prior = proposals[x['proposal']]['plan']['actions']
                initial = [t for t in trial if t['frame'] == start]
                final = [t for t in trial if t['frame'] == end]
                opts = [t['plan']['proposal_id'] for t in final]
                if x['option'] != 'A' and identity['version'] != 'V4':
                    assert adopted in opts
                actions = ''.join(m['action'][0].upper() for m in x['moves'])
                assert end - start == len(actions)
                chosen = adopted if adopted is not None else x['proposal']
                following = actual.get(end+1, {})
                stop = proposals[chosen]['plan']['actions'][0] == 'stop'
                reconsidered = False
                if index == 1 and identity['version']=='V10':
                    for log in path.glob('alarm-01/try-*/context.jsonl'):
                        for call in map(json.loads,log.read_text().splitlines()):
                            if call.get('tool')=='handoff' and call.get('result',{}).get('done') is False:
                                reconsidered = True
                yield dict(**identity, alarm=index, frame=start,reviewed_release=int(reconsidered),
                           trigger='stop' if prior[0]=='stop' else 'route',
                           choice=('E' if actions else '') + x.get('handoff_option',x['option']),
                           actions=actions, external=len(actions), handoff_at=x['handoff_at'],
                           probes_here=len(initial), probes_after_moving=len(trial)-len(initial),
                           changed_chunk_here=sum(t['plan']['actions']!=prior for t in initial),
                           final_probe_rank=opts.index(adopted)+1 if adopted in opts else '',
                           proposed_stop=int(stop),
                           expert_committed_stop=int(stop and following.get('executed')=='stop'
                                and following.get('actor')=='expert' and following.get('proposal_id')==chosen),
                           seconds=round(x['control_seconds'],3))
                trial, adopted = [], None
    assert not trial and index == episode['alerts']


def export():
    groups={i:g for g in ('pilot','expand') for i in (SCREEN/(g+'.txt')).read_text().split()}
    cases, alerts = [], []
    for num in (1,2,0,3,4,5,6,7,8,9,10):
        tag = f'sol{num:02d}'
        name = f'V{num}' if num else 'V2_repeat'
        scored = episodes(tag)
        info = {p.parent.name.split('-')[1]:p.parent for p in (OUT/tag).glob('batch-*/episode-*/paired_native.json')}
        for i, stage in groups.items():
            if i not in scored:
                continue
            r = scored[i]
            identity = dict(stage=stage,version=name,episode=i,seed=r['seed'])
            events = list(decisions(info[i], r, identity))
            assert sum(e['probes_here']+e['probes_after_moving'] for e in events)==r['probes']
            assert sum(e['external'] for e in events)==r['external']
            assert num!=7 or r['external_forward']==0
            assert num!=3 or r['external']==0
            assert num!=4 or r['probes']==0
            alerts.extend(events)
            cases.append(dict(**identity,native=r['before'],native_spl=r['base_spl'],
                success=r['after'],spl=r['spl'],**{k:r[k] for k in (
                'sol_full_success','sol_full_spl','sol_full_steps','sol_full_seconds','prefix_match','first_alarm',
                'decisions','interventions','external_each','external','external_forward','external_turns',
                'first_control_to_score_s','probes','total_expert_calls','steps','baseline_steps','total_s')}))
        print(tag,len(scored),dict(Counter(e['choice'] for e in alerts if e['version']==name)))
    write_table(OUT/'cases.csv',cases)
    write_table(OUT/'decisions.csv',alerts)


if __name__=='__main__':
    export()
