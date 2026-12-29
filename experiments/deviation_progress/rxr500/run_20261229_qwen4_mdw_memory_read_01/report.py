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
BASE=HERE.with_name('run_20261228_qwen4_detailed_01')/'final'/'paired.csv'
ORIGINAL=HERE.with_name('run_20261228_qwen4_aj_memory_read_01')/'full1/paired.csv'
ARMS={'no_spatiotemporal':'不回读时空记忆','no_progress':'不回读进度记忆','neither':'两种均不回读'}
NAMES={'original':'原版','MDW':'MDW 对照',**ARMS}
def load(p):
    return json.loads(p.read_bytes())
def read(p):
    with p.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def live():
    available={a:{p.parent.name for p in (RUN/a).glob('*/result.json')} for a in ARMS}
    status=load(RUN/'status.json')
    # A previously excluded card can rejoin the queue under a separate lease.
    sessions=list(RUN.glob('worker-*'))
    active=[load(f/'launch.json')['cards'][0] for f in sessions
            if (f/'launch.json').exists() and not (f/'exit.json').exists()]
    retries=sum(load(f/'worker.json').get('errors',0) for f in sessions if (f/'worker.json').exists())
    print(status['utc'],status['phase'],{k:len(v) for k,v in available.items()},
          'GPU',sorted(active),'retries',retries)
    common=set.intersection(*available.values())
    if not common:return {}
    out={v:{} for v in NAMES}
    for v,file in [('original',ORIGINAL),('MDW',BASE)]:
        for r in read(file):
            if r['variant']==v and r['tag'] in common:
                out[v][r['tag']]={c:int(r[c]) for c in ('alarm','early','forks','success')}
                out[v][r['tag']]['spl']=float(r['spl'])
        assert set(out[v])==common
    base=out['MDW']
    def one(pair):
        v,k=pair
        result=load(RUN/v/k/'result.json')
        rows=result['memory']['spatiotemporal']
        count=len({f['at'] for w in rows for f in w['forks']})
        return v,k,dict(alarm=int(bool(result['first'])),early=int(result['early']),forks=count)
    with ThreadPoolExecutor(8) as ex:
        for v,k,row in ex.map(one,[(v,k) for k in base for v in ARMS]):out[v][k]=row
    for v in ARMS:
        for k,row in out[v].items():
            row.update(success=base[k]['success'],spl=base[k]['spl'])
    return out

def final():
    summary=load(HERE/'full1/summary.json')
    out={v:{} for v in NAMES}
    for r in read(HERE/'full1/paired.csv'):
        group=out[r['variant']]
        assert r['tag'] not in group
        group[r['tag']]={k:float(r[k]) if k=='spl' else int(r[k]) for k in ['alarm','early','forks','success','spl']}
    for v,g in out.items():
        assert len(g)==500 and set(g)==set(out['MDW'])
        assert sum(t['alarm'] for t in g.values())==summary[v]['alarm']
        assert sum(t['early'] for t in g.values())==summary[v]['early']
    assert (summary['MDW']['alarm_failure'],summary['MDW']['alarm_success'])==(152,117)
    return out

def report(out,save=False):
    if not out:return
    base=out['MDW']
    n=len(base)
    success=sum(r['success'] for r in base.values())
    spl=mean(r['spl'] for r in base.values())
    text=['# MDW 记忆回读消融结果','',
          f'共同完成 {n} 条，其中导航失败 {n-success} 条，成功 {success} 条。各版均复用相同录制，原版、MDW 和三个消融组 SR 均为 {success}/{n}（{success/n:.1%}），含失败的平均 SPL 均为 {spl:.6f}。','',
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
                     '## 相对 MDW 的逐条变化','',
                     '每格依次为相对 MDW 新增报警的轨迹数和不再报警的轨迹数。','',
                     '| 版本 | 全程检出 | 全程误报 | 拟停前检出 | 拟停前误报 |','|---|---:|---:|---:|---:|',*deltas,'',
                     'MDW 本来就不回读 forks。去时空仅移除上一段事实，去进度移除拆分目标和进度证据。三组继续生成并保存两类记忆。模型仍能从原始任务指令、当前段视图和动作推断进度，上一轮事实也可能含有进度描述。两组禁读进度的请求均不包含目标数相关的解码约束。结果反映本批录制上的报警变化，不衡量接管后的导航收益。',''])
        (HERE/'full1/comparison.md').write_text('\n'.join(text))
    print('\n'.join(text))
if __name__=='__main__':
    done='--final' in sys.argv
    report(final() if done else live(),done)
