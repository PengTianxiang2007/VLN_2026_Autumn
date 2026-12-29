"""Paired, read-only progress on the completed intersection, or a saved final report."""
import csv
import json
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
RUN=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')/'full1'
BASE=HERE.with_name('run_20261228_qwen4_junctions_01')/'final'/'paired_500.csv'
ARMS={'no_spatiotemporal':'不回读时空记忆','no_progress':'不回读进度记忆','neither':'两种均不回读'}
NAMES={'original':'原版','AJ':'AJ 对照',**ARMS}
def load(p):
    return json.loads(p.read_bytes())
def read(p):
    with p.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def live():
    available={a:{p.parent.name for p in (RUN/a).glob('*/result.json')} for a in ARMS}
    status=load(RUN/'status.json')
    workers=status.get('workers',[])
    print(status['utc'],status['phase'],{k:len(v) for k,v in available.items()},
          'GPU',[w['cards'][0] for w in workers],
          'retries',sum(w['state'].get('errors',0) for w in workers),
          'failed launches',status.get('failed_launches',0))
    common=set.intersection(*available.values())
    base={r['轨迹']:r for r in read(BASE) if r['轨迹'] in common}
    assert len(base)==len(common)
    if not common:return {}
    out={v:{} for v in NAMES}
    for k,r in base.items():
        for v,prefix in [('original','原版'),('AJ','AJ')]:
            out[v][k]={col:int(r[prefix+' · '+name]) for col,name in
                [('alarm','全程报警'),('early','拟停前报警'),('forks','分叉记录数')]}
    def one(pair):
        v,k=pair
        result=load(RUN/v/k/'result.json')
        rows=result['memory']['spatiotemporal']
        count=len({f['at'] for w in rows for f in w['forks']})
        return v,k,dict(alarm=int(bool(result['first'])),early=int(result['early']),forks=count)
    with ThreadPoolExecutor(8) as ex:
        for v,k,row in ex.map(one,[(v,k) for k in base for v in ARMS]):out[v][k]=row
    for v,g in out.items():
        for k,row in g.items():
            row.update(success=int(base[k]['导航成功']),spl=float(base[k]['SPL']))
    return out

def final():
    summary=load(HERE/'full1/summary.json')
    out={v:{} for v in NAMES}
    for r in read(HERE/'full1/paired.csv'):
        group=out[r['variant']]
        assert r['tag'] not in group
        group[r['tag']]={k:float(r[k]) if k=='spl' else int(r[k]) for k in ['alarm','early','forks','success','spl']}
    for v,g in out.items():
        assert len(g)==500 and set(g)==set(out['AJ'])
        assert sum(t['alarm'] for t in g.values())==summary[v]['alarm']
        assert sum(t['early'] for t in g.values())==summary[v]['early']
    assert (summary['AJ']['alarm_failure'],summary['AJ']['alarm_success'])==(153,117)
    return out

def report(out,save=False):
    if not out:return
    base=out['AJ']
    n=len(base)
    success=sum(r['success'] for r in base.values())
    spl=mean(r['spl'] for r in base.values())
    text=['# AJ 记忆回读消融结果','',
          f'共同完成 {n} 条，其中导航失败 {n-success} 条，成功 {success} 条。各版均复用相同录制，原版、AJ 和三个消融组 SR 均为 {success}/{n}（{success/n:.1%}），含失败的平均 SPL 均为 {spl:.6f}。','',
          '| 版本 | 全程检出 | 全程误报 | 拟停前检出 | 拟停前误报 | 每条平均岔路记录 | 有记录轨迹 |',
          '|---|---:|---:|---:|---:|---:|---:|']
    deltas=[]
    for v,g in out.items():
        assert all((r['success'],r['spl'])==(base[k]['success'],base[k]['spl']) for k,r in g.items())
        cells=[NAMES[v]]
        changes=[]
        for kind in ['alarm','early']:
            for label in [0,1]:
                keys=[k for k in g if base[k]['success']==label]
                count=sum(g[k][kind] for k in keys)
                cells.append(f'{count}/{len(keys)}（{count/len(keys):.1%}）' if keys else '—')
                gain=sum(1 for k in keys if g[k][kind] and not base[k][kind])
                loss=sum(1 for k in keys if not g[k][kind] and base[k][kind])
                changes.append(f'+{gain} / −{loss}')
        cells.extend([f"{mean(r['forks'] for r in g.values()):.2f}", str(sum(r['forks']>0 for r in g.values()))])
        text.append('| '+' | '.join(cells)+' |')
        if v in ARMS:deltas.append('| '+' | '.join([NAMES[v],*changes])+' |')
    if save:
        text.extend(['','以最终失败轨迹为检出分母，以最终成功轨迹为误报分母。每条轨迹每项至多计一次。拟停前只计行进期间的报警，全程含拟停复核。岔路按同一轨迹内不同帧号计数，包含零记录轨迹。','',
                     '## 相对 AJ 的逐条变化','',
                     '每格依次为相对 AJ 新增报警的轨迹数和不再报警的轨迹数。','',
                     '| 版本 | 全程检出 | 全程误报 | 拟停前检出 | 拟停前误报 |','|---|---:|---:|---:|---:|',*deltas,'',
                     '消融只改变回读。模型仍能从原始任务指令、当前段视图和动作推断进度，上一轮事实也可能含有进度描述。两组禁读进度的请求均不包含目标数相关的解码约束。结果反映本批录制上的报警变化，不衡量接管后的导航收益。',''])
        (HERE/'full1/comparison.md').write_text('\n'.join(text))
    print('\n'.join(text))
if __name__=='__main__':
    done='--final' in sys.argv
    report(final() if done else live(),done)
