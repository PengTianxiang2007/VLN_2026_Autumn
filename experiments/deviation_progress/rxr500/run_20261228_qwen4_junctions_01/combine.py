"""Combine matching dev, validation and held-out results once per recording."""
from collections import Counter
from pathlib import Path
import csv,sys,json
from summarize import HERE,OUT,SPLIT,FOLDER,load,table,write,block,display,main as summarize
from variants import BATCHES,PROMPTS

def which(v,panel):
    stages=[name for name,(part,arms) in BATCHES.items() if panel==part and v in arms]
    assert len(stages)==1,(v,panel,stages)
    return stages[0]

def qualify(v):
    if v in FOLDER:
        rows=table(HERE/'control'/('counts_'+v+'.csv'))
    else:
        rows=[]
        for panel in ('dev','valid','test'):
            stage=which(v,panel)
            p=HERE/stage/('counts_'+v+'.csv')
            if not p.exists():summarize(stage)
            subset=table(p)
            assert set(r['tag'] for r in subset)==set(SPLIT[panel])
            assert all(r['variant']==v for r in subset)
            if panel!='dev':
                frozen=load(HERE/(stage+'_selection.json'))
                assert frozen['prompts'][v]==PROMPTS[v]
            rows.extend(subset)
    assert len(rows)==len(set(r['tag'] for r in rows))==500
    return {r['tag']:r for r in rows}

def equiv(pairs,ids):
    for k in ids:
        for item in ('success','spl','checks'):
            assert len(set(arm[k][item] for arm in pairs.values()))==1

def pair_delta(x,y,ids):
    delta={}
    for key in ('alarm','early'):
        for cls,n in (('0','failed'),('1','successful')):
            c=Counter((a[key],y[k][key]) for k,a in x.items() if k in ids and a['success']==cls)
            delta[key+'_'+n]=dict(added=c['0','1'],removed=c['1','0'],net=c['0','1']-c['1','0'])
    return delta

def summarize_all(arms,dest):
    dest.mkdir(exist_ok=True)
    pairs={v:qualify(v) for v in [*FOLDER,*arms]}
    ids=SPLIT['all']
    equiv(pairs,ids)
    panels={**SPLIT,'outside_dev':SPLIT['valid']+SPLIT['test'],'open':[k for k in ids if k.startswith('open_')],'F':[k for k in ids if k.startswith('F_')]}
    comparisons={}
    totals=[]
    for panel,keys in panels.items():
        stat={v:block([rows[k] for k in keys]) for v,rows in pairs.items()}
        for v,b in stat.items():
            totals.append(dict(panel=panel,**b))
            if panel in ('all','test'):print(panel,end=' ');display(b)
        comparisons[panel]=dict(versions=stat,transitions={v:{orig:pair_delta(pairs[orig],pairs[v],keys) for orig in FOLDER} for v in arms})
    write(dest/'metrics.csv',totals)
    (dest/'comparison.json').write_text(json.dumps(comparisons,ensure_ascii=False,indent=2)+'\n')
    labels={'original':'原版','no_forks':'第四版','T':'T 读写'}
    uniform=('records','at','alarm','early','tokens')
    names=('分叉记录数','记录帧号','全程报警','拟停前报警','首次与普通监督输出 token 合计')
    with (dest/'paired_500.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['轨迹','分组','导航成功','SPL']+[labels.get(v,v)+' · '+t for v in pairs for t in names])
        for k in ids:
            sub=next(s for s in ('dev','valid','test') if k in SPLIT[s])
            w.writerow([k,sub,pairs['original'][k]['success'],pairs['original'][k]['spl']]+[pairs[v][k][c] for v in pairs for c in uniform])
    md=['# 每 10 步监督的帧号提示对照','',
        '同一批原始导航轨迹，全部离线重放，不接管。每版每条轨迹只计一次。全程包括拟停复核。检出率以导航失败为分母，误报率以导航成功为分母，每条轨迹至少报警一次即计入。分叉数按轨迹内不同的 at 统计，包含零记录轨迹。不同帧可能指向同一地点。生成量是首次与普通监督每次调用的平均输出 token 数。','']
    for panel,title in [('all','500 条合计'),('test','留出 412 条'),('valid','候选验证 64 条'),('dev','开发 24 条'),('open','OpenNav 200 条'),('F','RxR F 300 条')]:
        stats=comparisons[panel]['versions']
        d=stats['original']
        md.extend(['## '+title,'',f"各版 SR 均为 {d['success']}/{d['n']}（{d['sr']:.1%}），含失败的平均 SPL 均为 {d['spl']:.6f}。",'',
                   '| 版本 | 有记录轨迹 | 记录总数 | 每条平均 | 每次输出 token | 全程检出 | 全程误报 | 拟停前检出 | 拟停前误报 |',
                   '|---|---:|---:|---:|---:|---:|---:|---:|---:|'])
        for v in ['original','no_forks','T',*arms]:
            r=stats[v]
            cells=[labels.get(v,v),str(r['with_forks']),str(r['records']),f"{r['mean']:.2f}",f"{r['tokens']:.1f}"]
            for key in ['alarm','early']:
                cells.extend([f"{r[key+'_tp']}/{r['failure']}（{r[key+'_recall']:.1%}）",f"{r[key+'_fp']}/{r['success']}（{r[key+'_fpr']:.1%}）"])
            md.append('| '+' | '.join(cells)+' |')
        md.append('')
    md.extend(['## 帧号提示',''])
    for v in arms:md.extend(['**'+v+'**  '+PROMPTS[v],''])
    md.extend(['[逐轨迹明细](paired_500.csv) · [配对变化](comparison.json)'])
    (dest/'comparison.md').write_text('\n'.join(md)+'\n')
if __name__=='__main__':
    assert len(sys.argv)>2
    summarize_all(sys.argv[2:],HERE/sys.argv[1])
