"""Write the cross-cohort report once the registered dispatcher exits. No model calls."""
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import select
from report import HERE, RAW, ROOT, read, snapshot

def append_once(path, text, token):
    if token not in path.read_text():
        with path.open('a') as f:
            f.write('\n'+text+'\n')

def main():
    state=read(RAW/'status.json')
    if state['phase'] not in ('complete','interrupted'):
        try:
            handle=os.pidfd_open(state['pid'])
        except ProcessLookupError:
            pass
        else:
            try:
                watcher=select.poll()
                watcher.register(handle,select.POLLIN)
                watcher.poll()
            finally:
                os.close(handle)
    final=read(RAW/'status.json')
    if final['pid']!=state['pid']:
        return
    summaries={k:read(HERE/k/'summary.json') for k in final['groups']}
    rows=snapshot()
    if rows:
        with (RAW/'paired_all.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(c for r in rows for c in r)))
            w.writeheader()
            w.writerows(rows)
    done=final['phase']=='complete' and final['scored']==final['total']==400
    desc='完成' if done else '退出，保留已评分记录'
    when=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    tag=f'调度记录 {state["pid"]}'
    lines=[f'## {when} · {tag}',f'本次运行{desc}，已评分 {final["scored"]}/400。合并明细位于同名 outputs 目录的 paired_all.csv。以下每组单独配对，平均 SPL 含失败。']
    for k,v in summaries.items():
        def fmt(key):
            x=v[key]
            if not v['scored']:return '暂无'
            return f"{x['success']}/{v['scored']}（{x['sr']:.1%}），SPL {x['spl']:.4f}"
        msg=f"{k} 原版 {fmt('baseline')}。V3-B {fmt('recovery')}。救回 {v['rescued']} 条，误伤 {v['harmed']} 条，技术中断 {len(v['technical_interruptions'])} 次。"
        lines.append(msg)
        append_once(HERE/k/'README.md',f'{when} · {tag}。'+msg,tag)
    append_once(HERE/'README.md','\n\n'.join(lines),tag)
    for file,prefix in [('docs/STATUS.md','../experiments/agent_recovery/'),('experiments/README.md','agent_recovery/'),('experiments/agent_recovery/README.md',''),(HERE.parent/'README.md',None)]:
        p=ROOT/file
        ref=(prefix+HERE.parent.name+'/' if prefix is not None else '')+HERE.name+'/README.md'
        append_once(p,f"{when} · [V3-B 双专家补充评测]({ref}){desc}，已评分 {final['scored']}/400。{tag}。",tag)

if __name__=='__main__':
    main()
