"""Construct two annotated nonterminal points reached by one real action sequence."""
from collections import Counter
import ast
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
ALIGN=HERE.parent/'run_20261226_03_oracle'
SPLIT=HERE.parent/'run_20261226_05_transfer'
sys.path[:0]=[str(ALIGN),str(SPLIT)]
from partition import ASSET,key,task_list,write
from fetch_alignment import FILE,valid
from prepare import CTRL
from align import SPECIAL

FORMS={**SPECIAL,'stopping':'stop','facing':'face','has':'have','an':'a','ll':'will','teh':'the',
       'them':'they','made':'make','using':'use','stop':'stop.','thought':'think','though':'through',
       've':'have','carpeted':'carpete','leaving':'leave'}


def offsets(text,sub):
    tokens=sum(sub,[])
    for pattern in [r'\w+',r'\w+(?:-\w+)*|/']:
        raw=list(re.finditer(pattern,text))
        if len(tokens)!=len(raw):continue
        for w,lemma in zip(raw,tokens):
            word=w.group().lower()
            if word not in [lemma+end for end in ('','s','es','ed','ing','d')] and FORMS.get(word)!=lemma:
                raise ValueError((text,word,lemma))
        return [raw[sum(map(len,sub[:j]))].start() for j in range(len(sub))]
    return None


def anchors(ep,g):
    text=ep['instruction']['instruction_text']
    route=ep['reference_path']
    assert g['scan']==Path(ep['scene_id']).stem and len(route)==len(g['path'])
    assert g['instructions'].count(text)==1
    i=g['instructions'].index(text)
    segs=g['chunk_view'][i]
    opts=[(r-1,j+1) for j,(l,r) in enumerate(segs[:-1])
          if l<r and math.dist(route[r-1],route[-1])>=3.25]
    if len(set(z[0] for z in opts))<2:return 'few_anchors',None
    sub=ast.literal_eval(g['new_instructions'])[i]
    if len(sub)!=len(segs) or any(a[1]>b[1] for a,b in zip(segs,segs[1:])):
        return 'bad_segments',None
    lo=offsets(text,sub)
    if lo is None:return 'bad_words',None
    early,late=opts[0],opts[-1]
    if sum(math.dist(a,b) for a,b in zip(route[early[0]:late[0]],route[early[0]+1:late[0]+1]))<1.5:
        return 'too_close',None
    points={}
    for label,(j,q) in zip(('early','late'),[early,late]):
        points[label]=dict(node=j,cut=q,text=text[lo[q]:])
    assert points['early']['text'].endswith(points['late']['text']) and early[1]<late[1]
    return 'candidate',points


def follow(ep,points,nav):
    import numpy as np
    import habitat_sim as hs
    from habitat_sim.utils.common import quat_from_coeffs,quat_rotate_vector,quat_to_coeffs
    graph=hs.scene.SceneGraph()
    cfg=hs.agent.AgentConfiguration()
    for a,x in zip(CTRL[1:],(.25,15.,15.)):cfg.action_space[a].actuation.amount=x
    agent=hs.Agent(graph.get_root_node().create_child(),cfg)
    agent.controls.move_filter_fn=nav.try_step
    state=hs.AgentState()
    state.position=np.asarray(ep['start_position'],dtype=np.float32)
    state.rotation=quat_from_coeffs(np.asarray(ep['start_rotation']))
    agent.set_state(state)
    route=np.asarray(ep['reference_path'],dtype=np.float32)
    moves=[]
    def yaw(v):return math.atan2(-v[0],-v[2])
    def diff(u,v):return (yaw(u)-yaw(v)+math.pi)%(2*math.pi)-math.pi
    def do(a):
        agent.act(CTRL[a])
        moves.append(a)
    def look():return quat_rotate_vector(agent.get_state().rotation,np.array([0.,0.,-1.]))
    try:
        labels={p['node']:z for z,p in points.items()}
        for j in range(1,max(labels)+1):
            follower=hs.GreedyGeodesicFollower(nav,agent,.25)
            try:plan=follower.find_path(nav.snap_point(route[j]))
            except hs.errors.GreedyFollowerError:return 'planning_failure'
            if not plan or plan[-1] is not None:return 'no_plan'
            for a in plan[:-1]:do(CTRL.index(a))
            if j not in labels:continue
            incoming=route[j]-route[j-1]
            if np.linalg.norm(incoming[[0,2]])<.05:return 'heading_undefined'
            n=round(diff(incoming,look())/math.radians(15))
            for _ in range(abs(n)):do(2 if n>0 else 3)
            st=agent.get_state()
            path=hs.ShortestPath()
            path.requested_start=st.position
            path.requested_end=np.asarray(ep['goals'][0]['position'],dtype=np.float32)
            if not nav.find_path(path):return 'goal_unreachable'
            d=math.dist(st.position,route[j])
            if d>.30:return 'projection_error'
            if path.geodesic_distance<3:return 'terminal'
            if not 0<len(moves)<500:return 'budget'
            err=abs(math.degrees(diff(incoming,look())))
            assert err<7.51
            points[labels[j]].update(xyz=st.position.tolist(),rotation=quat_to_coeffs(st.rotation).tolist(),
                actions=list(moves),goal_dist=float(path.geodesic_distance),h=len(moves),
                t=0,heading_error=err,node_error=d)
        a,b=points.values()
        assert a['h']<b['h'] and b['actions'][:a['h']]==a['actions']
        return 'ready'
    finally:agent.close()


def main():
    import habitat_sim as hs
    db,active,old=task_list()
    raw=(ASSET.parent/'FG-R2R'/FILE).read_bytes()
    assert valid(raw)
    fg={r['path_id']:r for r in json.loads(raw)}
    rows=[]; chosen=[]; seen=set(); navs={}
    for source,ids in [('open',active),('extra',old)]:
        for eid in sorted(ids,key=int):
            ep=db[eid]
            scene=Path(ep['scene_id']).stem
            status,points=anchors(ep,fg[ep['trajectory_id']])
            if points:
                if key(ep) in seen:status='same_path'
                else:
                    if scene not in navs:
                        navs[scene]=hs.PathFinder()
                        scene_path=ROOT/'backbone/streamvln/data/scene_datasets'/Path(ep['scene_id']).with_suffix('.navmesh')
                        assert navs[scene].load_nav_mesh(str(scene_path))
                    status=follow(ep,points,navs[scene])
            row=dict(eid=eid,scene=scene,src=source,status=status)
            if status=='ready':
                seen.add(key(ep))
                original=ep['instruction']['instruction_text']
                chosen.append(dict(row,original=original,points=points))
                for label,p in points.items():
                    for field in ('h','node','cut','goal_dist','heading_error','node_error'):
                        row[label+'_'+field]=p[field]
            rows.append(row)
    chosen.sort(key=lambda r:(r['src']!='open',r['scene'],int(r['eid'])))
    buf=io.StringIO()
    writer=csv.DictWriter(buf,list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    data=json.dumps(chosen,ensure_ascii=False,indent=1)+'\n'
    write(OUT/'anchors.json',data)
    write(HERE/'manifest.csv',buf.getvalue())
    print(len(chosen),sha256(data.encode()).hexdigest(),Counter((r['src'],r['status']) for r in rows))


if __name__=='__main__':main()
