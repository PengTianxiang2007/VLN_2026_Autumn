"""Export front-only inputs, with separate scoring files. Never send geometry to Qwen."""
import json
from pathlib import Path
from cohorts import HERE, OUT, SAMPLE, SEED, ROOT, read, sha, once, now
from capture import paths, paired_status


def write_once(p, value):
    p.parent.mkdir(exist_ok=True, parents=True)
    if p.exists():
        assert read(p) == value, p
        return
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False))
    tmp.replace(p)


def export(ref, expert, group, key):
    ident = ref['episode_id']
    native = OUT / 'native' / expert
    row = read(paths(expert, group, ident))
    assert row['scored'] and row['episode_id'] == ident and row['seed'] == SEED
    folder = native / row['capture']
    meta = read(folder / 'episode.json')
    assert str(meta['episode_id']) == ident and str(meta['trajectory_id']) == ref['trajectory_id']
    assert meta.get('scene', meta.get('scene_id')) == ref['scene'] == row['scene']
    trace = [json.loads(r) for r in (folder / 'trace.jsonl').read_text().splitlines()]
    assert len(trace) == row['steps'] + 1 and trace[-1]['terminal']
    assert trace[0]['action_id'] is None and not any(t['terminal'] for t in trace[:-1])
    rgb = folder if expert == 'asena' else folder / 'policy_front'
    assert all(t['step'] == j and folder / t.get('rgb',t.get('policy_front')) == rgb / f'{j:04d}.png'
               for j,t in enumerate(trace))
    assert len(list(rgb.glob('*.png'))) == len(trace)
    acts = [int(x['action_id']) for x in trace[1:]]
    assert set(acts[:-1]) <= {1,2,3} and (acts[-1] == 0 or len(acts) == (200 if expert=='asena' else 500))
    case = dict(key=key, capture=str(rgb.relative_to(ROOT)), instruction=meta['instruction'].strip(), actions=acts)
    truth = dict(key=key, expert=expert, seed=SEED, **ref, success=int(row['metrics']['success']),
                 spl=row['metrics']['spl'])
    write_once(OUT / 'scores' / (key+'.json'), truth)
    write_once(OUT / 'rgb' / (key+'.json'), case)
    return case


def validation_case(idx, ref):
    key = 'V%03d' % idx
    p = OUT / 'rgb' / (key + '.json')
    if p.exists():
        return read(p)
    src = paths('asena', 'a', ref['episode_id'])
    if not src.exists():
        return None
    if not read(src)['scored']:
        return {}
    return export(ref,'asena','a',key)


def seal(group, keys, skipped):
    details = dict(group=group, plan=sha(SAMPLE), skipped=skipped,
                   front={k:sha(OUT/'rgb'/(k+'.json')) for k in keys},
                   truth={k:sha(OUT/'scores'/(k+'.json')) for k in keys})
    p = HERE / (group + '_sealed.json')
    if p.exists():
        assert read(p) == details
    else:
        once(p, details)
    print(now(), group, 'sealed', len(keys), 'technical', len(skipped), flush=True)


def validation():
    plan = read(SAMPLE)
    keys, skipped = [], []
    for idx, ref in enumerate(plan['validation_asena'],1):
        x = validation_case(idx, ref)
        assert x is not None
        if x:
            keys.append(x['key'])
        else:
            skipped.append(ref['episode_id'])
    assert len(keys) + len(skipped) == 150
    seal('validation', keys, skipped)


def test():
    plan = read(SAMPLE)
    eligible, excluded = paired_status(plan)
    assert len(eligible) == len(set(eligible)) == 150
    refs = {r['episode_id']:r for r in plan['paired']}
    keys = []
    for idx, ident in enumerate(eligible,1):
        ref = refs[ident]
        images = [export(ref, expert, 'd', letter + '%03d' % idx)
                  for expert, letter in [('asena','A'),('streamvln','S')]]
        assert images[0]['instruction'] == images[1]['instruction']
        keys.extend(x['key'] for x in images)
    seal('paired', keys, excluded)


if __name__ == '__main__':
    import sys
    {'validation':validation, 'paired':test}[sys.argv[1]]()
