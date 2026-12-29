"""Export a minimal replay stream and an isolated score file after native recording."""
from plan import *
def export():
    plan=read(HERE/'independent.json')
    views,truth,invalid=[],[],[]
    routes=set()
    for card,lane in plan['lanes'].items():
        out=OUT/'native'/card
        run=read(out/'run.json')
        assert run['plan']==sha(HERE/'independent.json')
        complete=read(out/'complete.json')
        assert complete['scored']==50
        saved=0
        for ref in lane[:complete['recorded']]:
            ident=ref['episode_id']
            result=read(out/'scores'/(ident+'.json'))
            assert result['seed']==100 and result['episode_id']==ident
            folder=out/result['capture']
            meta=read(folder/'episode.json')
            assert meta['scene']==ref['scene'] and str(meta['trajectory_id'])==ref['trajectory_id']
            assert meta['episode_id']==ident
            if not result['scored']:
                invalid.append(ident)
                continue
            saved+=1
            rows=[json.loads(row) for row in (folder/'trace.jsonl').read_text().splitlines()]
            assert len(rows)==1+result['steps'] and rows[-1]['terminal']
            assert all(r['step']==i and r['policy_front']==f'policy_front/{i:04d}.png' for i,r in enumerate(rows))
            assert rows[0]['action_id'] is None and not any(r['terminal'] for r in rows[:-1])
            assert len(list((folder/'policy_front').glob('*.png')))==len(rows)
            actions=[int(r['action_id']) for r in rows[1:]]
            assert set(actions[:-1])<={1,2,3} and (actions[-1]==0 or len(actions)==500)
            k=f'F{len(views)+1:03d}'
            routes.add((ref['scene'],ref['trajectory_id']))
            views.append(dict(key=k,actions=actions,instruction=meta['instruction'].strip(),
                              capture=str((folder/'policy_front').relative_to(ROOT))))
            truth.append(dict(key=k,**ref,seed=100,success=int(result['metrics']['success']),spl=result['metrics']['spl']))
        assert saved==50
    assert len(views)==len(truth)==len(routes)==150
    for name,data in [('front',views),('reference',truth)]:
        p=OUT/(name+'.json')
        if not p.exists():once(p,data)
        assert read(p)==data
    once(HERE/'seals.json',dict(created=now(),seed=100,total=len(views),technical=invalid,
                              plan=sha(HERE/'independent.json'),front=sha(OUT/'front.json'),scores=sha(OUT/'reference.json')))
    print('Sealed',len(views),'technical',len(invalid))
if __name__=='__main__':export()
