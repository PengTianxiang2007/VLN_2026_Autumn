"""Render recorded RGB contact sheets and the floor slice through the first alarm."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
BATCHES = OUT.parents[2]
TEMPLATE = BATCHES / 'run_20261201_mixed200_action_rules_pair_01/exports/no_rules_alarm31_labels_02/online/index.html'

def read(path):
    return json.loads(path.read_text())

def main():
    import habitat_sim
    from PIL import Image
    sys.path.insert(0, str(ROOT / 'scripts'))
    from export_rxr_branch_replay import map_slice
    cases = read(HERE / 'sample.json')['cases']
    plans = {key: read(BATCHES / key / 'plan.json') for key in {r['source'] for r in cases}}
    meshes, media = {}, {}
    for row in cases:
        key = row['case']
        plan = plans[row['source']]
        task = next(t for t in plan['tasks'] if t['case'] == key)
        cap = Path(task['capture'])
        episode = read(cap / 'episode.json')
        trace = [json.loads(l) for l in (cap/'trace.jsonl').read_text().splitlines()]
        assert len(trace) == task['terminal'] + 1 and trace[-1]['terminal']
        poses = [[*t['pose']['xyz'], t['pose']['yaw_deg'], t['action_id']] for t in trace]
        scene = task['scene']
        if scene not in meshes:
            root = Path(plan['scoring_source']).parent.parents[3]
            mesh = root / 'backbone/streamvln/data/scene_datasets/mp3d' / scene / (scene+'.navmesh')
            pf = habitat_sim.PathFinder()
            assert pf.load_nav_mesh(str(mesh)), mesh
            meshes[scene] = pf
        dest = OUT / 'online/assets' / key
        full = OUT / 'offline_assets' / key
        dest.mkdir(parents=True, exist_ok=True)
        full.mkdir(parents=True, exist_ok=True)
        ref, goal = episode['reference_locations'], episode['goals'][0]
        floor = map_slice(meshes[scene], ref, poses, goal, row['alarm_B'], dest/'floor.png')
        sheets = []
        for i in range(0, len(trace), 9):
            sheet = Image.new('RGB', (1920, 1440))
            for j,t in enumerate(trace[i:i+9]):
                assert t['step'] == i+j
                with Image.open(cap/t['rgb']) as img:
                    assert img.size == (640,480)
                    sheet.paste(img, (j%3*640, j//3*480))
            name = str(i//9)
            sheet.save(full / (name+'.jpg'), quality=76)
            small = sheet.resize((960,720), Image.Resampling.LANCZOS)
            small.save(dest/(name+'.webp'), quality=42, method=2)
            sheets.append('assets/'+key+'/'+name+'.webp')
        media[key] = dict(id=str(episode['episode_id']), tag=key, scene=scene, floor=floor, ref=ref, goal=goal,
                          pose=poses, sheets=sheets, mapImage='assets/'+key+'/floor.png')
    (OUT/'media.json').write_text(json.dumps(media,separators=(',',':')))

if __name__ == '__main__':
    main()
