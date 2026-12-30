"""Report paired outcomes, interventions and request counts from immutable finished runs."""
from collections import Counter
import csv
from math import comb
from pathlib import Path
import json
import sys
from statistics import mean, median

from compare import C, D, N, Q, T, detail, lines, read, table


def grouped(info):
    counter = Counter()
    for x in info.values():
        k = 'original_success' if int(x['before']) else 'original_failure'
        c = 'intervention' if int(x['takeovers']) else ('released' if int(x['alarms']) else 'no_alarm')
        counter[(k,c,'n')] += 1
        counter[(k,c,'success')] += int(x['success'])
    return {k:{c:{f:counter[(k,c,f)] for f in ['n','success']} for c in ['no_alarm','released','intervention']}
            for k in ['original_success','original_failure']}


def compare(a,b):
    better = sum(a[k] > b[k] for k in a)
    worse = sum(a[k] < b[k] for k in a)
    n = better + worse
    p = min(1., 2 * sum(comb(n,i) for i in range(min(better,worse)+1)) / (2**n))
    return dict(gained=better, lost=worse, equal=len(a)-n, mcnemar_exact_two_sided=round(p,5))


def reviews(p,src):
    requests,repeat,duplicates,counts,elapsed,tokens,seen = 0,0,0,[],[],[],[]
    verdicts = Counter()
    for k,x in src.items():
        root = p/'episodes'/k/x['attempt']
        done = read(root/'result.json')
        assert done['episode_id']==k and int(x['seed'])==done['seed']==100
        for d in done['decisions']:
            a=root/d['alarm']
            v=read(a/'review.json')
            verdicts[v['verdict']]+=1
            assert v['verdict']==d['verdict'] and (d['option']=='A')==(v['verdict']=='false_alarm')
            stages=[z for z in lines(a/'turns.jsonl') if z['status']=='completed']
            assert [z['stage'] for z in stages]==(['review'] if d['option']=='A' else ['review','select','execute'])
            assert len(set(z['thread'] for z in stages))==1
            if p==Q/'b_full':
                assert all((z['service_tier'],z['model'],z['effort'])==('default','gpt-6.2-sol','high') for z in stages)
            obs=lines(a/'observations.jsonl')
            args=[tuple(z['arguments']['frames']) for z in obs if z['tool']=='observe' and 'error' not in z]
            requests+=len(args)
            repeat+=int(len(set(args))<len(args))
            duplicates+=len(args)-len(set(args))
            counts.append(len(v['frames']))
            elapsed.append(stages[0]['elapsed_s'])
            usage=[z['usage']['total'] for z in lines(a/'usage.jsonl') if z['stage']=='review']
            if usage:
                tokens.append(usage[-1]['inputTokens'])
            seen.append(sum(len(z)for z in args))
    def agg(a):
        return dict(mean=round(mean(a),3),median=round(median(a),3),n=len(a),min=min(a),max=max(a))
    return dict(verdicts=verdicts,review_observe_calls=requests,repeated_identical_requests=duplicates,
                reviews_with_repeat=repeat,unique_frames=agg(counts),review_s=agg(elapsed),
                cumulative_input_including_cache=agg(tokens),observed_frames_including_overlap=agg(seen))


def main():
    f='b_full'
    b,v=table(N/f),table(C/'v3')
    t=table(T)
    hist=read(D/'overnight/history.json')
    assert len(b)==100 and b.keys()==v.keys()==hist.keys()==t.keys()
    conf=set((N/'confirm.txt').read_text().split())
    dev=set((N/'development.txt').read_text().split())
    assert len(conf)==len(dev)==50 and conf.isdisjoint(dev) and conf|dev==b.keys()
    rows=detail(f,v,t,hist)
    c={k:table(C/k)for k in ('v1','v2')}
    for k,row in rows.items():
        row['划分']='确认组' if k in conf else '开发组'
        row['步数']=b[k]['steps']
        row['报警次数']=b[k]['alarms']
        row['原版对比']=('救回' if int(b[k]['success']) else '误伤') if b[k]['success']!=b[k]['before'] else '不变'
        for source,z in c.items():
            x=z[k]
            assert x['before']==b[k]['before'] and x['seed']==b[k]['seed']
            row.update({source+'成功':x['success'],source+'SPL':x['spl'],source+'接管次数':x['takeovers'],
                        source+'每次接管步数':x['moves_each'],source+'累计接管步数':x['moves'],
                        source+'首次接管至评分秒数':x['first_takeover_to_score_s'],source+'整条耗时秒数':x['elapsed_s']})
    data={k:int(r['success'])for k,r in b.items()}
    changes={tag:compare(data,{k:x[ col ] for k,x in rows.items()}) for tag,col in [('original','原版成功'),('V3','首轮V3成功'),('T2','T2成功')]}
    audit=dict(paired=changes,V3=dict(groups=grouped(v),reviews=reviews(D/'v3',v)),
               B=dict(groups=grouped(b),reviews=reviews(Q/'b_full',b)))
    (N/f/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps(audit,ensure_ascii=False))
    if len(sys.argv)>1:
        keys=['任务ID','seed','划分','原版对比','原版成功','原版SPL','T2成功','T2SPL','v1成功','v1SPL','v2成功','v2SPL','首轮V3成功','首轮V3SPL','当前成功','当前SPL']
        keys.extend(k for k in next(iter(rows.values())) if k not in keys)
        with Path(sys.argv[1]).open('w',encoding='utf-8-sig',newline='') as o:
            w=csv.DictWriter(o,fieldnames=keys)
            w.writeheader()
            w.writerows(rows.values())


if __name__=='__main__':
    main()
