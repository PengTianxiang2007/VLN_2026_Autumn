"""Build a self-contained report from the 180 formally scored attempts."""
import base64
import difflib
import hashlib
import json
import os
import sys
from pathlib import Path

from translate import ROOT, RUN, OUT, lines, pieces

sys.path.insert(0,str(ROOT/'scripts'))
from export_rxr_branch_replay import map_slice

def read(path):
    return json.loads(path.read_bytes())

def records(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]

def xz(point):
    return [round(point[0],3),round(point[2],3)]

def collect_cases():
    import habitat_sim
    meshes={}
    cases=[]
    for p in sorted((RUN/'round_1').glob('R*/score.json')):
        case=p.parent.name
        plan=read(RUN/'inputs'/case/'plan.json')
        task=plan['task']
        cap=Path(task['capture'])
        episode=read(cap/'episode.json')
        trace=[e['pose']['xyz'] for e in records(cap/'trace.jsonl')]
        alarm=plan['handoff_frame']
        checkpoints=read(RUN/'inputs'/case/'checkpoings.json')['checkpoints']
        ref=episode['reference_locations']; goal=episode['goals'][0]
        extent=list(ref)
        rounds=[]
        for i in range(1,10):
            folder=RUN/f'round_{i}'/case
            score=read(folder/'score.json')
            attempt=folder/score['attempt']
            assert score['seed']==100 and str(score['episode_id'])==str(task['episode_id'])
            assert read(attempt/'bank.json')['sha256']==read(RUN/'banks'/f'W{i-1}'/'revision.json')['sha256']
            actions=records(attempt/'actions.jsonl') if (attempt/'actions.jsonl').exists() else []
            start=read(attempt/'placement.json')['pose']['xyz']
            assert max(abs(a-b) for a,b in zip(start,trace[alarm]))<0.02
            intervals=[]
            for e in score['interventions']:
                a=e.get('start_global_frame',e['global_frame'])
                intervals.append([a,a+e['moves']])
            path=[xz(start)]; owners=[]; seq=[alarm]
            for action in actions:
                point=action['after']['xyz']; frame=action['frame_id']
                extent.append(point);path.append(xz(point));seq.append(frame)
                owners.append(int(any(a<frame<=b for a,b in intervals)))
            rounds.append(dict(ok=int(score['success']),spl=score['spl'],distance=score['distance'],moves=score['moves'],agent=score['total_agent_moves'],intervals=intervals,path=path,owners=owners,frames=seq))
        scene=task['scene']
        if scene not in meshes:
            pf=habitat_sim.PathFinder()
            assert pf.load_nav_mesh(str(Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN/mp3d'/scene/(scene+'.navmesh')))
            meshes[scene]=pf
        floor=OUT/(case+'.png')
        geo=map_slice(meshes[scene],extent,trace,goal,alarm,floor)
        geo['image']='data:image/png;base64,'+base64.b64encode(floor.read_bytes()).decode()
        cases.append(dict(id=case,episode=task['episode_id'],scene=scene,alarm=alarm,goal=xz(goal),ref=list(map(xz,ref)),baseline=list(map(xz,trace)),nodes=[e['frame'] for e in checkpoints],geo=geo,rounds=rounds,orig=score['original'],full=score['full_control']))
    assert len(cases)==20
    return cases

def collect_banks(trans):
    blobs={}; banks=[];prev={}
    for i in range(10):
        b=RUN/'banks'/f'W{i}'; files={};changes={}
        for p in sorted((b/'files').rglob('*')):
            if not p.is_file():continue
            text=p.read_text(); key=hashlib.sha256(text.encode()).hexdigest()
            name=p.relative_to(b/'files').as_posix();files[name]=key
            if key not in blobs:
                en=lines(text) if p.suffix=='.md' else text.splitlines()
                zh=[''.join(trans.get(s.strip(),s) for s in pieces(l)) for l in en] if p.suffix=='.md' else en
                blobs[key]=dict(en=en,zh=zh,raw=text)
            prior=prev.get(name)
            if prior!=key:
                a=blobs[prior]['en'] if prior else []
                changes[name]=[op for op in difflib.SequenceMatcher(None,a,blobs[key]['en'],autojunk=False).get_opcodes() if op[0]!='equal']
        revision=read(b/'revision.json')
        assert not (prev.keys()-files.keys())
        banks.append(dict(files=files,changes=changes,hash=revision['sha256'],parent=revision.get('parent'),basis=len(revision.get('scores',{})),summary=revision.get('summary','')))
        prev=files
    return banks,blobs

if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    cache=OUT/'cases.json'
    if '--maps' in sys.argv or not cache.exists():
        cache.write_text(json.dumps(collect_cases(),separators=(',',':')))
    if '--maps' not in sys.argv:
        banks,blobs=collect_banks(read(OUT/'translations.json'))
        data=json.dumps(dict(cases=read(cache),banks=banks,blobs=blobs),ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
        html=Path(__file__).with_name('view.html').read_text().replace('/*REPORT_DATA*/null',data)
        (OUT/'index.html').write_text(html)
