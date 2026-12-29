"""Pair with the locked 27B results only after both new runs are complete."""
import csv
from statistics import mean
from replay import HERE, OUT, inputs, jobs, save, load, utc
from prepare import OLD

def metrics(rows):
    success=sum(r['success'] for r in rows)
    d=dict(n=len(rows),success=success,sr=success/len(rows),spl=mean(r['spl'] for r in rows))
    for v in ['baseline27','adaptive','fixed10']:
        m=dict(calls=sum(r[v+'_calls'] for r in rows),checks=sum(r[v+'_checks'] for r in rows))
        for ok in (0,1):
            sub=[r for r in rows if r['success']==ok]
            name='success_alarms' if ok else 'failure_detections'
            m[name]=dict(n=len(sub),all=sum(r[v+'_alarm'] for r in sub),early=sum(r[v+'_early'] for r in sub))
        d[v]=m
    return d

def score():
    tasks=inputs()
    assert all((p/'result.json').is_file() for _,_,p in jobs(tasks))
    paired={}
    for file in ('confirm_pairs.csv','rxr_pairs.csv'):
        with (OLD/file).open() as f:
            for r in csv.DictReader(f):
                key=(r['group'],r['key'])
                assert key not in paired
                paired[key]=dict(group=key[0],key=key[1],expert=r['expert'],episode=r['episode'],
                    seed=100,success=int(r['success']),spl=float(r['spl']),baseline27_checks=int(r['calls']),
                    baseline27_calls=int(r['M192_calls']),baseline27_alarm=int(r['M192_alarm']),
                    baseline27_early=int(r['M192_early']))
    assert len(paired)==500
    for arm,c,p in jobs(tasks):
        r=load(p/'result.json')
        row=paired[c['group'],c['key']]
        assert r['sha']==c['sha'] and r['arm']==arm and r['checks']==c[arm] and r['expert']==row['expert']
        assert row['baseline27_checks']==c['adaptive']
        row.update({arm+'_alarm':int(r['first'] is not None),arm+'_early':int(r['early']),
            arm+'_first':r['first']['end'] if r['first'] else '',arm+'_calls':r['calls'],
            arm+'_checks':r['checks'],arm+'_retries':r['technical_retries']})
    with (HERE/'paired.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(next(iter(paired.values()))))
        w.writeheader()
        w.writerows(paired.values())
    data={}
    lines=['','## 已完成 '+utc(),'','两种监督均使用相同的原始轨迹。SR 和 SPL 对原版及两种纯监督完全相同。','',
           '| 数据集 | 专家 | 原版与纯监督 SR | 含失败 SPL | 监督 | 全程失败检出 | 全程成功报警 | 途中失败检出 | 途中成功报警 | 调用 |',
           '|---|---|---|---|---|---|---|---|---|---|']
    for g in ('open','F'):
        data[g]={}
        for exp in ('all','asena','streamvln'):
            d=metrics([r for r in paired.values() if r['group']==g and exp in ('all',r['expert'])])
            data[g][exp]=d
            for v in ('baseline27','adaptive','fixed10'):
                m=d[v]
                def count(field,k):
                    r=m[field]
                    return f"{r[k]}/{r['n']}（{100*r[k]/r['n']:.1f}%）"
                values=[count(field,k) for k in ('all','early') for field in ('failure_detections','success_alarms')]
                lines.append(f"| {g} | {exp} | {d['success']}/{d['n']}（{100*d['sr']:.1f}%） | {d['spl']:.6f} | {v} | "+' | '.join(values)+f" | {m['calls']} |")
    save(HERE/'summary.json',data)
    if '## 已完成' not in (HERE/'README.md').read_text():
        with (HERE/'README.md').open('a') as f:f.write('\n'.join(lines)+'\n')
    print(utc(),'scored',len(paired))
if __name__=='__main__':score()
