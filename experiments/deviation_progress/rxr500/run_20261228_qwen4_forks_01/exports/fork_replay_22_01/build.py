"""Build the offline replay directly from the read-only Q4/T memory and OpenNav captures."""
import base64
import csv
import hashlib
import io
import json
import math
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT, EXP = HERE.parents[5], HERE.parents[1]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
RUN = OUT.parents[1]
SOURCE = RUN.parent / 'run_20261227_qwen4_gguf_01' / 'inputs.json'
REVIEW = EXP / 'dev6/T_readback.json'
TEMPLATE = ROOT / 'experiments/agent_recovery/evo_recovery_v001/run_20261219_stream_three_full_01/exports/recovery_replay_01'


def read(p):
    return json.loads(p.read_bytes())


def compact(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def encode_image(path):
    from PIL import Image
    with Image.open(path) as img:
        buf = io.BytesIO()
        img.convert('RGB').save(buf, 'WEBP', quality=87, method=4)
        return 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode(), img.size


def extract():
    # Use the existing replay exporter for the same MP3D mesh, crop and floor handling.
    sys.path.insert(0, str(TEMPLATE))
    from mapdata import topdown, buildmesh
    OUT.mkdir(exist_ok=True, parents=True)
    reviewed = read(REVIEW)
    tags = {item['tag'] for item in reviewed}
    by_tag = {r['group']+'_'+r['key']: r for r in read(SOURCE)}
    scores = {(r['tag'], r['variant']): r for r in csv.DictReader((EXP/'dev6/paired.csv').open())}
    assert len(tags) == 22 and len(reviewed) == 59
    assert tags == {tag for (tag, v), r in scores.items() if v == 'T' and int(r['forks'])}
    cases, verification, files, cache = [], [], [], {}
    for tag in sorted(tags, key=lambda t: (int(t.split('-')[1]), t)):
        row = by_tag[tag]
        captured = ROOT / row['capture']
        ep = read(captured / 'episode.json')
        scene, eid = ep['scene_id'], str(ep['episode_id'])
        assert row['key'].split('-')[1] == eid and row['instruction'].strip() == ep['instruction'].strip()
        frames = [json.loads(s) for s in (captured / 'trace.jsonl').read_text().splitlines()]
        assert [r['step'] for r in frames] == list(range(len(frames)))
        assert [r['action_id'] for r in frames[1:]] == row['actions'] and frames[-1]['terminal']
        folder = RUN / 'dev6/T' / tag
        result = read(folder / 'result.json')
        assert result['sha'] == row['sha'] and result['key'] == row['key']
        steps = result['memory']['spatiotemporal']
        final = {f['at']: (j, f) for j, w in enumerate(steps) for f in w['forks']}
        events = []
        for n, a in enumerate(reviewed, 1):
            if a['tag'] != tag:
                continue
            f, j = a['fork'], a['row_index']
            assert final[f['at']] == (j, f)
            assert a['window'] == [steps[j]['start'], steps[j]['end']]
            assert f['at'] in {v for w in steps[:j+1] for v in w['views']}
            assert 0 <= f['choice'] <= len(f['exits']) and (f['choice'] == 0) == (f['via'] == 0)
            if f['via']:
                assert f['at'] < f['via'] <= steps[j]['end']
            reads = []
            for req in a['reads']:
                q = read(folder / req['file'])['input']['data']
                assert q['prior']['latest_fork'] == req['latest_fork'] == f and q['start'] == req['start']
                reads.append([req['start'], req['end']])
            events.append(dict(n=n, **f, window=a['window'], views=steps[j]['views'], reads=reads,
                               status=a['assessment'], note=a['note']))
        events.sort(key=lambda e: e['at'])
        baseline, treatment = [scores[tag, v] for v in ('original', 'T')]
        assert all(baseline[k] == treatment[k] for k in ('success', 'spl'))
        assert len(events) == len(final) == int(treatment['forks'])
        assert all(0 <= v < len(frames) for w in steps for v in w['views'])
        track, length = [], 0.
        for r in frames:
            pose = r['pose']
            xyz = pose['xyz']
            if track:
                length += math.dist(track[-1]['xyz'], xyz)
            # MP3D map axes are +X right and +Z down. Forward is local -Z.
            yaw = -math.pi / 2 - math.radians(pose['yaw_deg'])
            x,y,z,w = pose['quaternion_xyzw']
            assert abs(math.cos(yaw) + 2*(x*z+y*w)) < 1e-4
            assert abs(math.sin(yaw) - (2*(x*x+y*y)-1)) < 1e-4
            track.append(dict(xyz=xyz, yaw=yaw, dist=math.dist(xyz, ep['goals'][0]),
                              action={None:None,1:'forward',2:'left',3:'right',0:'stop'}[r['action_id']],
                              actor='expert', hit=r['collided'], path=length))
            files.append(captured / r['rgb'])
        mesh = dict(scene_id='mp3d/'+scene+'/'+scene+'.glb', goals=[dict(position=ep['goals'][0])])
        if scene not in cache:
            cache[scene] = buildmesh(mesh)
        mp, miss = topdown(mesh, ep['reference_locations'], [track], cache[scene])
        # Retain only viewer data, excluding absolute poses, paths and unpublished prompt fields.
        mp['path'] = [[q[0],q[1],q[2],q[3],q[5],q[7],q[8]] for q in mp.pop('tracks')[0]]
        checks = [dict(start=w['start'], end=w['end'], alarm=w['alarm'], stop=w['stop'],
                       views=w['views']) for w in steps]
        cases.append(dict(id=tag, eid=eid, expert={'asena':'ASENA','streamvln':'StreamVLN'}[row['expert']],
                          scene=scene, instruction=row['instruction'], success=int(treatment['success']),
                          spl=float(treatment['spl']), checks=checks, events=events, map=mp))
        verification.append(dict(tag=tag, frames=len(frames), stored=len(final), off_mesh=miss,
                                 levels=len(mp['grid']), result_sha256=digest(folder/'result.json'),
                                 trace_sha256=digest(captured/'trace.jsonl'), paired_scores_match=True))
        print(tag, len(frames), 'frames, grid', mp['w'], mp['h'], 'off mesh', miss, flush=True)
    stats = Counter(a['assessment'] for a in reviewed)
    summary = dict(trajectories=len(cases), frames=len(files), stored=len(reviewed), assessment=stats,
                   trajectories_with_valid=sum(any(f['status']=='ok' for f in c['events']) for c in cases),
                   read_back=sum(bool(a['reads']) for a in reviewed),
                   success=sum(c['success'] for c in cases), mean_spl=sum(c['spl'] for c in cases)/len(cases),
                   readback_sha256=digest(REVIEW), off_mesh=sum(x['off_mesh'] for x in verification))
    assert (stats['ok'], summary['trajectories_with_valid'], summary['read_back']) == (20,16,39)
    print(summary, flush=True)
    (OUT/'data.json').write_text(compact(cases))
    images, sizes = [], Counter()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for uri, size in pool.map(encode_image, files):
            images.append(uri)
            sizes[str(size)] += 1
    summary['sizes'] = sizes
    (OUT/'media.json').write_text(compact(images))
    (OUT/'verification.json').write_text(json.dumps(dict(summary=summary,cases=verification),indent=2)+'\n')
    print('Encoded', len(images), sizes, flush=True)


def assemble():
    cases, images = read(OUT/'data.json'), read(OUT/'media.json')
    assert read(OUT/'verification.json')['summary']['readback_sha256'] == digest(REVIEW)
    translations = {int(i): [a,b,note] for i,a,b,note in csv.reader((HERE/'translations.tsv').open(),delimiter='\t')}
    instructions = read(HERE/'instructions.json')
    assert len(translations) == 59
    pos = 0
    for case in cases:
        count = len(case['map']['path'])
        case['rgb'] = images[pos:pos+count]
        pos += count
        case['instruction'] = [instructions[case['eid']], case['instruction']]
        for e in case['events']:
            a,b,note = translations.pop(e['n'])
            assert len(e['exits']) == 2 and all([a,b,note])
            e['exits'] = [[a,b],e['exits']]
            e['note'] = [e['note'],note]
    assert not translations and pos == len(images)
    html = (HERE/'index.html').read_text()
    for token, name in [('STYLE','style.css'),('MAP','map.js'),('APP','app.js')]:
        assert html.count('@@'+token+'@@') == 1
        html = html.replace('@@'+token+'@@',(HERE/name).read_text())
    assert html.count('@@DATA@@') == 1
    html = html.replace('@@DATA@@',compact(cases).replace('<',r'\u003c'))
    (OUT/'index.html').write_text(html)
    print('offline', (OUT/'index.html').stat().st_size, digest(OUT/'index.html'))


if __name__ == '__main__':
    if '--assemble' not in sys.argv:
        extract()
    if '--extract' not in sys.argv:
        assemble()
