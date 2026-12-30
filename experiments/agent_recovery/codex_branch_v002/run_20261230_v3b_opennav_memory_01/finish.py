"""Compare each ablation against historical V3-B and native on identical scored IDs."""
import csv
import json
from datetime import datetime, timezone
from statistics import mean

from prepare import ROOT, HERE, ARMS
from after import OUT, read
from report import snapshot, table

NAMES = {'no_spatiotemporal':'禁读时空记忆','no_progress':'禁读进度记忆','neither':'两种记忆均禁读'}


def metrics(pairs, full):
    if not pairs:
        return dict(n=0)
    ref = [full[r['episode']] for r in pairs]
    assert len(pairs)==len({r['episode'] for r in pairs})
    assert all(r['seed']==b['seed']=='100' and r['before']==b['before'] for r,b in zip(pairs,ref))
    def calc(rows, k, spl):
        successes = sum(int(r[k]) for r in rows)
        return dict(success=successes,sr=successes/len(rows),spl=mean(float(r[spl]) for r in rows))
    return dict(n=len(pairs),native=calc(pairs,'before','base_spl'),
                full_b=calc(ref,'success','spl'),ablation=calc(pairs,'success','spl'),
                gained=sum(a['success']=='1' and b['success']=='0' for a,b in zip(pairs,ref)),
                lost=sum(a['success']=='0' and b['success']=='1' for a,b in zip(pairs,ref)))


def append(path, marker, message):
    if marker not in path.read_text():
        with path.open('a') as f:
            f.write('\n'+message+'\n')


def main():
    state = read(OUT/'status.json')
    if state.get('phase') not in ('complete','interrupted'):
        raise RuntimeError('Dispatcher has not stopped')
    full = {r['episode']:r for r in table(HERE/'full_b.csv')}
    rows = snapshot()
    if rows:
        with (OUT/'paired_all.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
            writer.writeheader()
            writer.writerows(rows)
    summaries = {}
    when = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    marker = '消融调度记录 '+str(state['pid'])
    total = state['scored']
    status = '完成' if state['phase']=='complete' else '中断'
    header = f'{when} · {marker}，{status}，已评分 {total}/300。'
    lines = ['## '+header,'以下按各组已评分的同 ID、同 seed 对照，平均 SPL 含失败。']
    for key in ARMS:
        q = metrics(table(HERE/key/'paired.csv'),full)
        q['interruptions'] = len(read(HERE/key/'summary.json')['technical_interruptions'])
        assert q['n']==state['groups'][key]['scored']
        summaries[key] = q
        def fmt(label):
            if not q['n']:
                return '暂无'
            m = q[label]
            return f"{m['success']}/{q['n']}（{m['sr']:.1%}），SPL {m['spl']:.4f}"
        message = (f"{NAMES[key]}。原版 {fmt('native')}。完整 V3-B {fmt('full_b')}。"
                   f"消融 {fmt('ablation')}。相对完整 V3-B 新增成功 {q.get('gained',0)} 条，"
                   f"损失 {q.get('lost',0)} 条。技术中断 {q['interruptions']} 次。")
        lines.append(message)
        append(HERE/key/'README.md',marker,header+message)
    (HERE/'comparison.json').write_text(json.dumps(summaries,indent=2)+'\n')
    append(HERE/'README.md',marker,'\n\n'.join(lines))
    for f,base in [('docs/STATUS.md','../experiments/agent_recovery/'),
                   ('experiments/README.md','agent_recovery/'),('experiments/agent_recovery/README.md',''),
                   (HERE.parent/'README.md',None)]:
        link = (base+HERE.parent.name+'/' if base is not None else '')+HERE.name+'/README.md'
        append(ROOT/f,marker,f'[StreamVLN Recovery 记忆消融]({link}) · '+header)
    print('\n'.join(lines))


if __name__=='__main__':
    main()
