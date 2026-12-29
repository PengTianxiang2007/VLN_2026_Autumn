"""Paired descriptive comparison of five fixed-10 replay designs."""
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
from report import HERE, RUN, read, table, summarize

T=HERE.with_name('run_20261228_qwen4_forkst500_01')
WRITE=HERE.with_name('run_20261228_qwen4_forksnoread500_01')
NONE=HERE.with_name('run_20261228_qwen4_noforks500_01')
NAMES={'original':'原版','T':'T 读写','T_no_read':'T 只写不读','no_forks':'完全移除','fork_frames':'只存帧号'}
ARMS=list(NAMES)
SPLIT=read(HERE/'split.json')

def verify_transcript(tag):
    folder=RUN/'fork_frames'/tag
    data=read(folder/'result.json')
    counts=Counter()
    stored=[f for row in data['memory']['spatiotemporal'] for f in row['forks']]
    shown=[]
    for i in range(data['calls']):
        call=read(folder/f'call-{i:04d}.json')
        inp,answer=call['input'],call['answer']
        kind=inp['kind']
        if kind=='segment':
            assert set(inp['data']['prior'])=={'proof','last_fact'}
        elif kind=='initial':
            assert 'prior' not in inp['data']
        elif kind=='stage':assert isinstance(inp['data'],str)
        else:assert kind=='approach' and set(inp['data'])=={'instruction','start','current','executed'}
        if kind in ('initial','segment'):
            assert all(set(f)=={'at'} for f in answer['forks'])
            shown.extend(f for f in answer['forks'] if f['at'] in inp['frames'])
        else:
            assert not isinstance(answer,dict) or 'forks' not in answer
        counts[kind]+=1
    assert shown==stored
    return counts

def prepare():
    rows={v:{} for v in ARMS}
    for exp,variants in [(T,['original','T']),(WRITE,['T_no_read']),(NONE,['no_forks']),(HERE,['fork_frames'])]:
        for r in table(exp/'full/paired.csv'):
            arm=r['variant']
            if arm in variants:
                assert r['tag'] not in rows[arm]
                rows[arm][r['tag']]=r
        assert read(exp/'split.json')==SPLIT
    keys=SPLIT['all']
    assert len(set(keys))==len(keys)==500
    assert all(set(k)==set(keys) for k in rows.values())
    for key in keys:
        for name in ('success','spl','checks'):
            assert len({r[key][name] for r in rows.values()})==1
    return rows

def rates(s,name):
    p=s[name]
    return [f"{p['detected']}/{s['failures']}（{p['recall']:.1%}）",f"{p['false_alarms']}/{s['success']}（{p['false_positive_rate']:.1%}）"]

def totals(rows,ids):
    panel={v:summarize([rows[v][k] for k in ids]) for v in ARMS}
    transitions={}
    for left,right in [('original','T'),('T','T_no_read'),('T_no_read','no_forks'),('original','no_forks'),
                       ('original','fork_frames'),('T','fork_frames'),('T_no_read','fork_frames'),('no_forks','fork_frames')]:
        changes={}
        for flag in ('alarm','early'):
            for val,group in ((0,'failed'),(1,'successful')):
                n=Counter((int(rows[left][k][flag]),int(rows[right][k][flag]))
                          for k in ids if int(rows[left][k]['success'])==val)
                changes[flag+'_'+group]=dict(added=n[0,1],removed=n[1,0])
        transitions[left+'_to_'+right]=changes
    return dict(versions=panel,changes=transitions)

def main():
    assert read(RUN/'status.json')['phase']=='complete'
    keys=SPLIT['all']
    rows=prepare()
    with ThreadPoolExecutor(6) as pool:
        counts=sum(pool.map(verify_transcript,keys),Counter())
    assert sum(counts.values())==read(HERE/'full/summary.json')['fork_frames']['calls']
    panels={'all':keys,'open':[k for k in keys if k.startswith('open_')],
            'F':[k for k in keys if k.startswith('F_')],'outside_dev':[k for k in keys if k not in SPLIT['development']]}
    panel_names={'all':'全部 500 条','open':'OpenNav 200 条','F':'RxR F 300 条','outside_dev':'剔除提示开发样本的 476 条'}
    report={name:totals(rows,ids) for name,ids in panels.items()}
    report['checked_requests_fork_frames']=counts
    (HERE/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    codes={'forks':'分叉记录数','choices':'已选路记录数','alarm':'全程报警','early':'拟停前报警'}
    columns=[(v,col) for v in ARMS for col in codes
             if col!='choices' or v not in ('no_forks','fork_frames')]
    with (HERE/'paired_500.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['轨迹','导航成功','SPL']+[NAMES[v]+' · '+codes[col] for v,col in columns])
        for tag in keys:
            w.writerow([tag,rows['T'][tag]['success'],rows['T'][tag]['spl']]+
                       [rows[v][tag][col] for v,col in columns])
    md=['# 固定 10 步的五版配对结果','',
        '每版独立监督同一批录制，不接管导航。全程含拟停复核。检出率以最终失败的轨迹为分母，误报率以最终成功的轨迹为分母。各分子按至少一次报警的轨迹计数。分叉数包含零记录轨迹，按每个观察帧最后一次存档计数，不做主观过滤。同一地点可能在多帧被重复记录。','']
    for panel,ids in panels.items():
        block=report[panel]['versions']
        nav=block['original']
        md.extend(['## '+panel_names[panel],'',
                   f"五版 SR 均为 {nav['success']}/{len(ids)}（{nav['sr']:.1%}），含失败的平均 SPL 均为 {nav['spl']:.6f}。",'',
                   '| 版本 | 存档总数 | 平均每条 | 有存档轨迹 | 全程检出 | 全程误报 | 拟停前检出 | 拟停前误报 |',
                   '|---|---:|---:|---:|---:|---:|---:|---:|'])
        for v in ARMS:
            r=block[v]
            cols=[NAMES[v],str(r['forks']),f"{r['mean_forks']:.3f}",str(r['with_forks']),*rates(r,'alarm'),*rates(r,'early')]
            md.append('| '+' | '.join(cols)+' |')
        md.append('')
    md.extend(['原版保留原先的分叉要求。T 读写采用第六轮 T 提示，T 只写不读将 prior.latest_fork 设为 null。完全移除版从输入和结构化输出中删除该字段及分叉提取要求。只存帧号版在完全移除版上增加一句“请在 forks 中记录本段出现分叉点的帧号。”每项只有 at，历史分叉不传入后续判断。五版均保留路线判断与进度证据。','',
               '[逐轨迹明细](paired_500.csv) · [计数和配对变化](comparison.json)'])
    (HERE/'comparison.md').write_text('\n'.join(md)+'\n')
    print((HERE/'comparison.md').read_text().split('## OpenNav')[0])
    print('Frame-only requests checked',counts)
    print('Pairwise changes',report['all']['changes'])

if __name__=='__main__':main()
