"""Snapshot completed pairs and partial controls separately, without contacting a model."""
from datetime import datetime, timezone
import time
from breakdown import csv_rows
from score import OUT,read,events

def score(success,spl):
    return ('成功' if int(success) else '失败')+f" / {float(spl):.4f}"

def header():
    return ['| ID | ASENA 原版 / SPL | V2 / SPL | 接管次数 | 各次外部动作 | 累计 | 首次接管后秒数 | Sol 完全接管 成败 / SPL / 步数 / 秒 |',
            '|---:|---|---|---:|---|---:|---:|---|']

def run():
    now=datetime.now(timezone.utc)
    stats=read(OUT/'summary.json')
    rows=csv_rows(OUT/'paired.csv') if stats['n'] else []
    finalized=set(x['episode'] for x in rows)
    assert len(finalized)==stats['n']
    text=['# OpenNav-100 · ASENA-VLN-4B 与 Codex V2', '',now.strftime('%Y-%m-%d %H:%M:%S UTC')+' 的配对统计。首接管后秒数包含交还后运行至终局的时间。缺少同条件的 Sol 完全代走记录。','']
    n=len(rows)
    for title,key in [('原版','native'),('V2','v2')]:
        if n:
            s=stats[key]
            text.append(f"- {title} {s['success']}/{n}（{s['sr']:.1%}），含失败的平均 SPL {s['spl']:.4f}。")
        else:
            text.append(f'- {title} 暂无，已评分 0 条。')
    text+=['','## 已配对评分','']+header()
    for x in rows:
        base=score(x['before'],x['base_spl'])
        v2=score(x['after'],x['spl'])
        text.append(f"| {x['episode']} | {base} | {v2} | {x['interventions']} | {x['external_each'].replace(' ',' + ') or '—'} | {x['external']} | {x['first_control_to_score_s'] or '—'} | NA |")
    inflight=[]
    for state in sorted(OUT.glob('gpu?.json')):
        st=read(state)
        key=st['current']
        if not key or key in finalized:
            continue
        base=OUT/'native'/('episode-'+key)/'result.json'
        folder=OUT/'episodes'/('episode-'+key)
        result=read(base) if base.exists() and base.read_bytes().endswith(b'\n') else None
        before=score(result['success'],result['spl']) if result else '进行中'
        log=folder/'events.jsonl'
        started=None
        steps=[]
        if log.exists():
            for e in events(folder):
                if e['kind']=='takeover':
                    if started is None:
                        started=e['seconds']
                    steps.append(0)
                if e['kind']=='observation' and e['actor']=='external':
                    steps[-1]+=1
        elapsed='—'
        if started is not None:
            elapsed=f"约 {max(0,e['seconds']-started+time.time()-log.stat().st_mtime):.1f}"
        moves=' + '.join(map(str,steps)) or '—'
        inflight.append(f"| {key} | {before} | 待评分 | {len(steps)} | {moves} | {sum(steps)} | {elapsed} | NA |")
    if inflight:
        text+=['','## 截止时仍在运行，不计入上表','']+header()+inflight
    (OUT/'progress.md').write_text('\n'.join(text)+'\n')
    print(*text[4:6],*inflight,sep='\n')

if __name__=='__main__':
    run()
