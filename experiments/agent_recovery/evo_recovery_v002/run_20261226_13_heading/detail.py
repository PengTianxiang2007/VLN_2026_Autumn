"""Per-arm execution accounting for experiment 13 and the declared replay in 25."""
from run import HERE,OUT,YAW,ARMS,read
from paired import table


def main():
    selected=read(OUT.parent/'run_20261226_25_yaw_choice/committed.json')
    arm={(r['eid'],r['state']):r['arm'] for r in selected}
    cases=read(OUT/'heading.json')
    assert len(arm)==82 and len(cases)==82
    rows=[]
    for r in cases:
        e=r['eid']
        folder=OUT/'episodes'/('episode-'+e)
        s=read(folder/'scored.json')
        t,h=r['t'],r['h']+6
        for st in YAW:
            for label in ARMS:
                tag=st+'_'+label
                v=read(folder/(tag+'.json'))
                assert v['episode_id']==e and s['seed']==100 and v['success']==s['success'][tag]
                assert h-t<=64 and h+len(v['actions'])<=500
                rows.append(dict(eid=e,seed=100,scene=r['scene'],src=r['src'],yaw=st,arm=label,t=t,
                     handback=h,takeovers=1,moves=h-t,total_moves=h-t,steps=h+len(v['actions']),
                     selected25=int(arm[e,st]==label) if (e,st) in arm else None,
                     native=r['native'],native_spl=r['native_spl'],success=v['success'],spl=v['spl'],
                     seconds_from_reset=v['elapsed'],seconds_from_takeover=None,sol_full=None,sol_full_spl=None,
                     sol_full_moves=None,sol_full_seconds=None))
    assert sum(r['selected25'] or 0 for r in rows)==82
    table(HERE/'arms.csv',rows)


if __name__=='__main__':main()
