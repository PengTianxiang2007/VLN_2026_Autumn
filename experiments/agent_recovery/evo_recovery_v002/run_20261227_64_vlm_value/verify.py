"""Independently recompute the two primary comparisons from the exported records. Python 3.9+."""
from collections import Counter,defaultdict
import csv,hashlib,json,math
from pathlib import Path

P=Path(__file__).resolve().parent

def load(name):
    return json.loads((P/(name+'.json')).read_bytes())

def records(name):
    with (P/(name+'.csv')).open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))

def close(a,b):
    assert abs(a-b)<1.e-9,(a,b)

def test(diffs):
    wins=diffs.count(1)
    losses=diffs.count(-1)
    n=wins+losses
    return min(1.,2*sum(math.comb(n,i) for i in range(1+min(wins,losses)))/(2**n))

def flip(d):
    counts=Counter({0:1})
    for v in d:
        prev,counts=counts,Counter()
        for s,num in prev.items():
            counts[s+v]+=num
            counts[s-v]+=num
    return sum(n for s,n in counts.items() if abs(s)>=abs(sum(d)))/(2**len(d))

def main():
    if not __debug__:raise RuntimeError('Run without -O')
    if (P/'SHA256SUMS').exists():
        for line in (P/'SHA256SUMS').read_text().splitlines():
            expected,file=line.split('  ',1)
            assert Path(file).name==file and hashlib.sha256((P/file).read_bytes()).hexdigest()==expected,file
    meta=load('summary')
    overall=meta['all']
    config=load('design')
    assert hashlib.sha256((P/'design.json').read_bytes()).hexdigest()==meta['integrity']['seal']
    rows=records('paired')
    assert config['ids']==[r['eid'] for r in rows]
    assert len(set(config['ids']))==len(rows)==100 and {r['seed'] for r in rows}=={'100'}
    arms=records('arms')
    traces={(r['eid'],r['arm']):r for r in arms}
    checks=records('geometry')
    replay={(r['eid'],r['arm']):r for r in checks}
    assert len(traces)==len(arms)==len(replay)==len(checks)==400
    interventions=defaultdict(list)
    for q in records('interventions'):
        assert q['arm'] in 'BCD'
        interventions[q['eid'],q['arm']].append(q)
    for r in rows:
        e=r['eid']
        alarm=int(r['alarm'])
        assert r['prefix_equal']=='1' and bool(alarm)==bool(r['t'])
        assert max(int(r[k]) for k in 'ABC')==int(r['any_ABC'])
        assert int(r['D_only'])==int(r['D']>r['any_ABC'])
        assert int(r['ABC_only'])==int(r['D']<r['any_ABC'])
        for k in 'ABCD':
            a=traces[e,k]
            c=replay[e,k]
            assert r['scene']==a['scene']==c['scene'] and r['seed']==a['seed']==c['seed']
            actions=a['actions']
            prefix=int(r['t']) if alarm else len(traces[e,'A']['actions'])
            assert actions[:prefix]==traces[e,'A']['actions'][:prefix]
            assert len(actions)==int(a['steps'])==int(c['steps'])<=500
            assert set(actions)<=set('FLRS') and 'S' not in actions[:-1]
            assert int(r[k])==int(a['success'])==int(c['verified_sr'])==int(actions.endswith('S') and float(c['d_goal_m'])<3.)
            d0=float(c['d_start_m'])
            spl=d0/max(d0,float(c['travel_m']))*int(r[k])
            assert abs(spl-float(r[k+'_spl']))<.001
            close(float(a['spl']),float(r[k+'_spl']))
            log=interventions[e,k]
            active=[q for q in log if int(q['takeover'])]
            assert len(log)==int(a['decisions']) and len(active)==int(a['takeovers'])<=3
            assert [int(q['moves']) for q in active]==list(map(int,a['each'].split()))
            assert sum(len(q['commands']) for q in active)==int(a['moves'])==int(r[k+'_moves'])
            if active:close(float(active[0]['takeover_to_end_s']),float(a['first_takeover_to_score_s']))
            for q in active:
                t,h=int(q['alarm']),int(q['handback'])
                assert 0<=h-t==len(q['commands'])<=24 and actions[t:h]==q['commands']
            if k=='A':assert not log
            elif alarm:assert log and log[0]['alarm']==r['t']
            else:assert not log and actions==traces[e,'A']['actions']
        if alarm:
            h=int(r['first_b_or_c_h'])
            assert traces[e,'B']['actions'][:h]==traces[e,'C']['actions'][:h]
    for label,subset in [('all',rows),('alarm',[r for r in rows if r['alarm']=='1']),
                         ('silent',[r for r in rows if r['alarm']=='0'])]:
        assert len(subset)==meta[label]['n']
        for k in 'ABCD':
            ref=meta[label]['scores'][k]
            won=sum(int(r[k]) for r in subset)
            spl=math.fsum(float(r[k+'_spl']) for r in subset)/len(subset)
            assert won==ref['success']
            close(won/len(subset),ref['sr'])
            close(spl,ref['spl'])
            if label=='all':print(k,f"{won}/{len(subset)}",f"SPL {spl:.4f}")
    assert sum(int(r['any_ABC']) for r in rows)==overall['any_ABC']
    for name in ['D_only','ABC_only']:
        assert [r['eid'] for r in rows if int(r[name])]==overall[name]
    for field in ['p_scene','p_episode']:
        raw=[]
        for k in 'BC':
            delta=[int(r['D'])-int(r[k]) for r in rows]
            by_scene=Counter()
            for r,x in zip(rows,delta):by_scene[r['scene']]+=x
            ref=overall['D-'+k]
            assert ref['win']==delta.count(1) and ref['loss']==delta.count(-1)
            close(sum(delta)/len(rows),ref['delta_sr'])
            close(math.fsum(float(r['D_spl'])-float(r[k+'_spl']) for r in rows)/len(rows),ref['delta_spl'])
            p=flip(list(by_scene.values())) if field=='p_scene' else test(delta)
            close(p,ref[field])
            raw.append((p,k))
        for p,k in raw:
            adjusted=min(1.,max(p,2*min(raw)[0]))
            close(adjusted,overall['D-'+k][field+'_holm'])
            print('D-'+k,field,'raw',round(p,6),'Holm',round(adjusted,6))
    print('OK. 100 tasks, 400 runs. CPU geometry is read from geometry.csv.')

if __name__=='__main__':main()
