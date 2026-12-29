"""Reconstruct AJ's saved frame numbers and the exact time each was written."""
import sys, base64, math
from select_cases import HERE, OUT, ROOT, SOURCE, load, sha, json
TEMPLATE=ROOT/'experiments/agent_recovery/evo_recovery_v001/run_20261219_stream_three_full_01/exports/recovery_replay_01'

def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',',':'), allow_nan=False)

def extract():
    sys.path.insert(0,str(TEMPLATE))
    from mapdata import buildmesh, topdown
    src={r['group']+'_'+r['key']:r for r in load(SOURCE)}
    images=load(OUT/'media.json')
    cache, cases, audit = {}, [], []
    for e in load(HERE/'selection.json')['entries']:
        tag=e['id']
        result=OUT.parents[1]/e['phase']/'AJ'/tag/'result.json'
        r=src[tag]
        assert e['result_sha256']==sha(result)
        d=load(result)
        assert d['sha']==r['sha']
        rows=d['memory']['spatiotemporal']
        fi=next(i for i,w in enumerate(rows) if w['alarm'])
        a=rows[fi]
        assert a==d['first'] and e['first']==a['end'] and e['stop']==a['stop']
        seen, checks = {}, []
        for j,w in enumerate(rows):
            chk={k:w[k] for k in ('start','end','views','alarm','stop','verdict','executed')}
            chk['approach']=w.get('approach_views',[])
            chk['marks']=[f['at'] for f in w['forks']]
            checks.append(chk)
            for f in w['forks']:
                at=f['at']
                assert f=={'at':at} and at in w['views'] and at<=w['end']
                seen.setdefault(at,dict(at=at,check=j,saved=w['end'],status='pre' if j<fi else 'now' if j==fi else 'post'))
        events=[seen[at] for at in sorted(seen)]
        assert sorted(seen)==e['at'] and len(events)==e['stored']
        assert e['prior']==sum(m['check']<fi for m in events)
        assert e['through']==sum(m['check']<=fi for m in events)
        p=ROOT/r['capture']
        parent=p.parent if p.name=='policy_front' else p
        ep=load(parent/'episode.json')
        refep=ep
        if p.name=='policy_front':
            refep=load(ROOT/src['F_A'+r['key'][1:]]['capture']/'episode.json')
        eid=str(ep['episode_id'])
        assert eid==str(refep['episode_id']) and ep['goals']==refep['goals']
        assert r['instruction'].strip()==ep['instruction'].strip()==refep['instruction'].strip()
        scene=ep.get('scene_id') or ep['scene']
        assert scene==(refep.get('scene_id') or refep['scene'])
        goal=ep['goals'][0]
        trace=parent/'trace.jsonl'
        fs=[json.loads(line) for line in trace.read_text().splitlines()]
        assert len(fs)==len(images[tag]) and [v['step'] for v in fs]==list(range(len(fs)))
        assert [v['action_id'] for v in fs[1:]]==r['actions']
        assert all(0<=t<len(fs) for w in checks for t in [w['end'],*w['views'],*w['approach']])
        track, distance=[],0.
        for z in fs:
            pose=z['pose']
            if 'xyz' in pose:
                xyz=pose['xyz']
                yaw=-math.pi/2-math.radians(pose['yaw_deg'])
                x,y,zq,w=pose['quaternion_xyzw']
            else:
                xyz=pose['position']
                yaw=-math.pi/2-pose['heading_rad']
                w,x,y,zq=pose['rotation_wxyz']
            assert abs(math.cos(yaw)+2*(x*zq+y*w))<1e-4
            assert abs(math.sin(yaw)-(2*(x*x+y*y)-1))<1e-4
            if track:distance+=math.dist(track[-1]['xyz'],xyz)
            track.append(dict(xyz=xyz,yaw=yaw,dist=math.dist(xyz,goal),path=distance,
                              action={None:None,1:'forward',2:'left',3:'right',0:'stop'}[z['action_id']],
                              actor='expert',hit=z.get('collided',False)))
        mesh=dict(scene_id='mp3d/'+scene+'/'+scene+'.glb',goals=[dict(position=goal)])
        if scene not in cache:cache[scene]=buildmesh(mesh)
        mp,miss=topdown(mesh,refep['reference_locations'],[track],cache[scene])
        mp['path']=[[q[0],q[1],q[2],q[3],q[5],q[8]] for q in mp.pop('tracks')[0]]
        cases.append(dict(n=e['n'],id=tag,scene=scene,eid=eid,expert={'asena':'ASENA','streamvln':'StreamVLN'}[r['expert']],
                          dataset='OpenNav' if r['group']=='open' else 'RxR',instruction=r['instruction'],
                          first=e['first'],fi=fi,prior=e['prior'],through=e['through'],stop=e['stop'],fact=a['fact'],
                          evidence=None if e['stop'] else a['evidence'],stage=d['memory']['progress'].get('arrival',{}).get('stage',''),
                          map=mp,events=events,checks=checks))
        audit.append(dict(n=e['n'],id=tag,frames=len(fs),checks=len(checks),first=e['first'],prior=e['prior'],
                          through=e['through'],stored=len(events),off_mesh=miss,levels=len(mp['grid']),
                          trace_sha256=sha(trace),result_sha256=sha(result)))
        print(e['n'],tag,len(fs),len(events),'off mesh',miss,flush=True)
    summary=dict(trajectories=len(audit), frames=sum(v['frames'] for v in audit),checks=sum(v['checks'] for v in audit),
                 prior=sum(v['prior']>0 for v in audit), through=sum(v['through']>0 for v in audit),
                 recorded=sum(v['stored']>0 for v in audit), empty=sum(v['stored']==0 for v in audit),
                 stop=sum(c['stop'] for c in cases),marks=sum(v['stored'] for v in audit),off_mesh=sum(v['off_mesh'] for v in audit))
    assert [summary[k] for k in ('trajectories','frames','prior','through','recorded','empty')]==[40,5864,27,28,30,10]
    (OUT/'data.json').write_text(compact(cases))
    (OUT/'verification.json').write_text(json.dumps(dict(summary=summary,cases=audit),indent=2)+'\n')
    print(summary)

def assemble():
    cases=load(OUT/'data.json')
    images=load(OUT/'media.json')
    def translations(name,key):
        result={}
        for line in (HERE/(name+'.tsv')).read_text().splitlines():
            i,zh=line.split('\t')
            en=cases[int(i)-1][key]
            assert en and zh and en not in result
            result[en]=zh
        assert set(result)=={c[key] for c in cases if c[key]}
        return result
    tasks=translations('instructions','instruction')
    facts=translations('facts','fact')
    pool, urls={},[]
    for c in cases:
        c['instructionZh']=tasks[c['instruction']]
        c['factZh']=facts.get(c['fact'],'')
        c['rgb']=[]
        for key in images[c['id']]:
            if key not in pool:
                data=(OUT/'encoded'/(key+'.webp')).read_bytes()
                assert data[8:12]==b'WEBP'
                pool[key]=len(urls)
                urls.append('data:image/webp;base64,'+base64.b64encode(data).decode())
            c['rgb'].append(pool[key])
        assert len(c['rgb'])==len(c['map']['path'])
    html=(HERE/'index.html').read_text()
    for key,file in [('STYLE','style.css'),('MAP','map.js'),('APP','app.js')]:
        html=html.replace('@@'+key+'@@',(HERE/file).read_text())
    payload=compact(cases).replace('<',r'\u003c')
    # Keep base64 in small, independent ASCII blocks for the offline browser parser.
    blocks='\n'.join('<script type="application/json" class="media">'+compact(urls[i:i+32])+'</script>' for i in range(0,len(urls),32))
    (OUT/'index.html').write_text(html.replace('@@DATA@@',payload).replace('@@MEDIA@@',blocks))
    print('Images',len(urls),'HTML size',(OUT/'index.html').stat().st_size)
if __name__=='__main__':
    if '--assemble' not in sys.argv:extract()
    if '--extract' not in sys.argv:assemble()
