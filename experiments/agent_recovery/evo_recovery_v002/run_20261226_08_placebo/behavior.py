"""Post hoc descriptions of the frozen expert's behavior, including STOP and failed paths."""
from donors import HERE,OUT,ORACLE,MEMORY,BASE
import sys
import gzip
import os
import json
from pathlib import Path
from statistics import mean
sys.path.insert(0,str(HERE.parent))
from paired import read,describe,compare,dump,table,project,compact

ARMS=('original','prefix','history','reverse','repeat','foreign')


def main():
    assets=Path(os.environ.get('VLN_RESOURCE_ROOT',HERE.parents[6]/'resources'))/'assets/StreamVLN'
    db={str(t['episode_id']):t for t in json.load(gzip.open(assets/'opennav100/rand100.json.gz'))['episodes']}
    rows=[]
    for r in read(ORACLE/'matched.json'):
        eid=r['eid']
        road=db[eid]['reference_path']
        b=read(BASE/f'episode-{eid}/result.json')
        row=dict(eid=eid,seed=100,scene=r['scene'],moving=int(r['goal_dist']>=3.),goal_dist=r['goal_dist'],
                  native=b['success'],native_spl=b['spl'])
        for i,arm in enumerate(ARMS):
            folder=[ORACLE,MEMORY,OUT][0 if i==0 else 1 if i<3 else 2]/f'episodes/episode-{eid}'
            q=read(folder/(arm+'.json'))
            assert q['success']==read(folder/'scored.json')['success'][arm]
            acts=q['actions']
            h=r['h']
            pts=q['xyz'][h:]
            assert len(pts)==len(acts)+1 and len(acts)
            window=[project(x,road) for x in pts[1:17]]
            stop16=int(q['success'] and len(acts)<=16)
            advance=int(any(d<=1. and u-r['sh']>=1. for d,u in window))
            for key,val in dict(success=q['success'],spl=q['spl'],advance16=advance,progress16=int(stop16 or advance),
                        f=int(acts[0]==1),turn=int(acts[0] in (2,3)),stop=int(acts[0]==0),
                        stop4=int(0 in acts[:4]),f4=int(acts[:4]==[1]*4),forward4=acts[:4].count(1),
                        stop16=int(0 in acts[:16]),stop16_ok=stop16,off16=int(any(d>1 for d,u in window)),
                        delta16=window[-1][1]-r['sh']).items():
                row[arm+('_'+key if key!='success' else '')]=val
                if key in ('f','f4','stop','stop4','progress16'):row[arm+'_'+key+'_spl']=0.
        rows.append(row)
    info={}
    for name,sub in (('moving',[r for r in rows if r['moving']]),('near',[r for r in rows if not r['moving']])):
        out={'n':len(sub),'native':describe(sub,'native')}
        for arm in ARMS:
            data=describe(sub,arm)
            for k in ('advance16','progress16','f','turn','stop','stop4','f4','stop16','stop16_ok','off16'):
                data[k]=sum(r[arm+'_'+k] for r in sub)
            data['mean_forward4']=mean(r[arm+'_forward4'] for r in sub)
            data['mean_delta16']=mean(r[arm+'_delta16'] for r in sub)
            out[arm]=data
            print(name,arm,compact(data),*(k+'='+str(data[k]) for k in ('f','turn','stop','f4','stop4','progress16','off16')))
        for a,b in [('original','repeat'),('original','history'),('repeat','history'),('foreign','prefix')]:
            for k in ('f','f4','stop4','progress16'):
                v=compare(sub,a+'_'+k,b+'_'+k)
                out[f'{b}_vs_{a}_{k}']={x:v[x] for x in ('win','loss','delta_sr','p_episode','p_scene')}
        info[name]=out
    for row in rows:
        for key in list(row):
            if key.endswith('_spl') and key[:-4] not in (*ARMS,'native'):del row[key]
    table(HERE/'behavior.csv',rows)
    dump(HERE/'behavior.json',info)


if __name__=='__main__':main()
