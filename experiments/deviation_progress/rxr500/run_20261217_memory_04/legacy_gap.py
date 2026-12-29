"""Where do the prior OpenNav alarms come from? Descriptive only. No RxR outcomes."""
import json,math
from report import HERE,OUT,panel,save,read,score,sources,Counter

def collect():
    prior={r['key']:r for r in read(OUT.with_name('run_20261217_ablation_01')/'frames.csv') if r['group']=='open'}
    base={r['key']:r for r in read(HERE.with_name('run_20261217_spatial_04')/'cases_open.csv') if r['version']=='M13-lite'}
    assert len(base)==len(prior)==200
    records=[]
    for phase in ('dev','screen','larger'):
        for (g,k,c),r in zip(panel(phase),score(phase,'M39')):
            u=prior[k];old=base[k]
            assert (r['key'],r['episode'],r['success'])==(k,u['episode'],int(u['success']))
            assert bool(u['full'])==bool(int(old['alarm']))
            raw=sources.DATA['open']
            t=json.loads((raw/'json_pass'/(k+'.json')).read_text())['windows'][-1]
            old_r=bool(u['no_stop']);old_s=bool(u['stop_only'])
            assert bool(u['full'])==(old_r or old_s)
            goal=t.get('final_review',{}).get('judgment','')
            end=t.get('endpoint',{}).get('position','')
            near=t.get('proximity',{}).get('location','')
            local=t.get('local_check',{}).get('proximity','')
            labels=t['read']
            stage='';B=0;global_ballot=0;stage_gap=0
            if t['stop']:
                q=json.loads((raw/'stage'/(k+'.json')).read_text())['extra']['stage'][-1]
                assert q['t']==t['end']
                lp=q['lp'];stage='ABCD'[lp.index(max(lp))]
                B=max(lp[0],lp[2],lp[3])-lp[1]
                stage_gap=math.log(sum(math.exp(lp[i]) for i in (0,2,3)))-lp[1]
                global_ballot=json.loads((raw/'binary'/(k+'.json')).read_text())['extra']['end']['global']
            records.append(dict(key=k,expert=r['expert'],success=r['success'],phase=phase,
                old=int(bool(u['full'])),old_route=int(old_r),old_stop=int(old_s),old_reason=old['reason'],
                now=r['alarm'],now_route=r['early'],now_stop=r['terminal'],stop=int(t['stop']),
                end=end,near=near,local=local,goal=goal,initial=t['initial'],base=t['stop_level'],proposal=labels['stop'],
                st=stage,stage_margin=round(B,4),distance=round(stage_gap,4),global_margin=global_ballot))
    return records

def counts(rows,select):
    return tuple(sum(bool(select(r)) for r in rows if r['success']==s and r['expert']==e) for e in ['asena','streamvln'] for s in (0,1))

def summaries(rows):
    proposals={'old':lambda r:r['old'],'now':lambda r:r['now'],
               'old_route':lambda r:r['old_route'],'now_route':lambda r:r['now_route'],
               'old_stop':lambda r:r['old_stop'],'now_stop':lambda r:r['now_stop'],
               'old_route + now_stop':lambda r:r['old_route'] or r['now_stop'],
               'now_route + old_stop':lambda r:r['now_route'] or r['old_stop'],
               'missing_now':lambda r:r['old'] and not r['now'],
               'missing_old':lambda r:r['now'] and not r['old']}
    for name,f in proposals.items():print(name,counts(rows,f))
    print('STOP alone then with current transit (ASENA hit,alert,Stream hit,alert)')
    only=[r for r in rows if r['stop']]
    for name,f in {'stated':lambda r:r['proposal'] in ('elsewhere','short'),
                'stage':lambda r:r['st']!='B','stage_strong':lambda r:r['stage_margin']>1.5,
                'stage_mult':lambda r:r['distance']>1.5,
                'global':lambda r:r['global_margin']>1.5,
                'endpoint':lambda r:r['end'] in ('outside','wrong_place'),
                'separation':lambda r:r['near'] in ('ahead','other'),
                'position':lambda r:r['local']=='far',
                'specific':lambda r:r['goal'] in ('unfinished','wrong'),
                'base':lambda r:r['base']==2,
                'initial':lambda r:r['initial'],
                'dissent':lambda r:r['goal'] in ('unfinished','wrong') or r['global_margin']>1.5,
                'stage+global':lambda r:r['stage_margin']>1.5 or r['global_margin']>1.5}.items():
        print(name,counts(only,f),counts(rows,lambda r:r['now_route'] or (r['stop'] and f(r))))
    print('old-only failures')
    for r in rows:
        if r['success'] or r['now'] or not r['old']:continue
        print(' '.join(str(r[k]) or '-' for k in ['key','old_reason','base','proposal','end','near','local','goal','st','stage_margin','global_margin']))

if __name__=='__main__':
    a=collect()
    save(HERE/'legacy_gap_open.csv',a)
    summaries(a)
