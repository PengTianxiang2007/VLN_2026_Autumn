"""Extract two descriptive examples for the PDF from already scored action logs, CPU only."""
from prepare import HERE,BASE,MANIFEST,ROOT,read
from report import old_traces
from verify import records
from geometry import Walker
from paired import dump
import os,math,json,gzip

def points(v):return [[round(float(s),5) for s in p] for p in v]

def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    paired={r['eid']:r for r in records('paired')}
    arms={(r['eid'],r['arm']):r for r in records('arms')}
    geo={(r['eid'],r['arm']):r for r in records('geometry')}
    with gzip.open(MANIFEST.with_name('rand100.json.gz')) as f:
        tasks={str(q['episode_id']):q for q in json.load(f)['episodes']}
    src={q['eid']:q for q in read(HERE/'sources.json')['rows']}
    walker=Walker(ROOT)
    data={}
    for e in ['156','1056']:
        r=paired[e]
        v,log=old_traces(src[e],'D')
        task=tasks[e]
        pts=points(task['reference_path'])
        item=dict(eid=e,seed=100,scene=r['scene'],reference=pts,alarm=int(r['t']),
                  instruction=v['instruction'].strip(),arms={},D_decisions=[])
        for d in v['decisions']:
            item['D_decisions'].append(dict(frame=d['effective_at'],choice=d['option'],
                command=(d.get('expert_input') or {}).get('instruction'),external_actions=len(d['moves'])))
        for k in 'ABCD':
            a=arms[e,k]
            u=geo[e,k]
            xyz=walker.trace(task,a['actions'])
            assert abs(walker.geodesic(xyz[-1])-float(u['d_goal_m']))<1.e-5
            assert a['stopped']=='1'
            item['arms'][k]=dict(xyz=points(xyz),final_distance_m=float(u['d_goal_m']),
                success=int(a['success']),first_handback=int(r['first_b_or_c_h']) if k in 'BC' else None)
        item['goal']=points([task['goals'][0]['position']])[0]
        assert len({tuple(row['xyz'][item['alarm']]) for row in item['arms'].values()})==1
        data[e]=item
        allpts=pts+[item['goal']]+[v for a in item['arms'].values() for v in a['xyz']]
        print(e,'xyz spans',[(round(min(dim),2),round(max(dim),2)) for dim in zip(*allpts)],'goal',item['goal'])
    dump(HERE/'examples.json',data)

if __name__=='__main__':main()
