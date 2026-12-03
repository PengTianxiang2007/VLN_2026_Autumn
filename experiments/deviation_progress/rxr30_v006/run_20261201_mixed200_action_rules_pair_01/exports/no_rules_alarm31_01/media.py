"""Create the RGB sheets and floor crop at the alarm node from recorded trajectories."""
import json
import sys
from pathlib import Path
from PIL import Image
import habitat_sim

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
sys.path.insert(0,str(ROOT/'scripts'))
from export_rxr_branch_replay import map_slice

OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
RUN=OUT.parents[1]
def read(p):
    return json.loads(p.read_text())

def main():
    plan=read(RUN/'plan.json')
    archive=Path(plan['scoring_source']).parent
    meshroot=archive.parents[3]/'backbone/streamvln/data/scene_datasets/mp3d'
    tasks={t['case']:t for t in plan['tasks']}
    OUT.mkdir(parents=True,exist_ok=True)
    meshes={}; records={}
    for k in read(HERE/'cohort.json')['cases']:
        t=tasks[k]; cap=Path(t['capture']); eid=t['episode_id']
        episode=read(cap/'episode.json'); q=read(RUN/'no_rules'/k/'result.json')
        traces=[json.loads(l) for l in (cap/'trace.jsonl').read_text().splitlines()]
        poses=[[*r['pose']['xyz'],r['pose']['yaw_deg'],r['action_id']] for r in traces]
        assert len(traces)==t['terminal']+1 and traces[-1]['terminal']
        scene=cap.parents[1].name
        if scene not in meshes:
            pf=habitat_sim.PathFinder()
            assert pf.load_nav_mesh(str(meshroot/scene/(scene+'.navmesh'))),scene
            meshes[scene]=pf
        dest=OUT/'online/assets'/k; dest.mkdir(parents=True,exist_ok=True)
        floor=map_slice(meshes[scene],episode['reference_locations'],poses,episode['goals'][0],q['alarm_B'],dest/'floor.png')
        sheets=[]
        for i in range(0,len(traces),9):
            sheet=Image.new('RGB',(1920,1440))
            for j,row in enumerate(traces[i:i+9]):
                assert row['step']==i+j
                with Image.open(cap/row['rgb']) as rgb: sheet.paste(rgb,(j%3*640,j//3*480))
            fname=dest/f'{i//9}.jpg';sheet.save(fname,quality=76)
            sheets.append(fname.relative_to(OUT/'online').as_posix())
        records[k]=dict(id=eid,scene=scene,floor=floor,ref=episode['reference_locations'],goal=episode['goals'][0],
                        pose=poses,sheets=sheets,mapImage=f'assets/{k}/floor.png')
    (OUT/'media.json').write_text(json.dumps(records,separators=(',',':')))

if __name__=='__main__': main()
