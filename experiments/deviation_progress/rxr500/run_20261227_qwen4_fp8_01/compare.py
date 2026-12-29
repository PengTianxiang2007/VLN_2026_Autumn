"""Join BF16 and FP8 by frozen recording and clock only after both runs finish."""
from pathlib import Path
from statistics import mean
import json,csv
HERE=Path(__file__).resolve().parent
ORIG=HERE.with_name('run_20261227_qwen4_m192_01')
ROOT=HERE.parents[3]
def read(folder):
    with (folder/'paired.csv').open() as f:rows=list(csv.DictReader(f))
    keyed={(r['group'],r['key']):r for r in rows}
    assert len(rows)==len(keyed)==500
    return keyed

def metrics(rows):
    n=len(rows)
    d=dict(n=n,sr=sum(r['success'] for r in rows)/n,success=sum(r['success'] for r in rows),
           spl=mean(r['spl'] for r in rows))
    for prefix in ['bf16','fp8']:
        d[prefix+'_calls']=sum(r[prefix+'_calls'] for r in rows)
    for ok in [0,1]:
        subset=[r for r in rows if r['success']==ok]
        for field in ('alarm','early'):
            events=[(r['bf16_'+field],r['fp8_'+field]) for r in subset]
            d[('success_alarms' if ok else 'failure_detections')+'_'+field]=dict(
                n=len(events),bf16=sum(x for x,y in events),fp8=sum(y for x,y in events),
                bf16_only=events.count((1,0)),fp8_only=events.count((0,1)),
                both=events.count((1,1)),neither=events.count((0,0)))
    return d

def compare():
    assert (HERE/'inputs.sha.json').read_bytes()==(ORIG/'inputs.sha.json').read_bytes()
    b,f=read(ORIG),read(HERE)
    assert b.keys()==f.keys()
    rows=[]
    for key,base in b.items():
        other=f[key]
        row={k:base[k] for k in ['group','key','episode','expert','seed','success','spl']}
        assert all(value==other[k] for k,value in row.items())
        assert int(row['seed'])==100
        row.update(success=int(row['success']),spl=float(row['spl']))
        for arm in ('adaptive','fixed10'):
            assert base[arm+'_checks']==other[arm+'_checks']
            r=dict(row,arm=arm,checks=int(base[arm+'_checks']))
            for name,record in [('bf16',base),('fp8',other)]:
                for field in ['alarm','early','calls','retries']:
                    r[name+'_'+field]=int(record[arm+'_'+field])
                r[name+'_first']=record[arm+'_first']
            rows.append(r)
    out={}
    lines=['# Qwen4-35B-A3B 原权重与官方 FP8 配对比较','',
        '两种精度均使用同一批原始导航录制。全程包含拟停。两组在同一轨迹上独立生成记忆，不改变导航动作。','',
        '|数据集|专家|激活|共同导航 SR|共同 SPL|BF16 失败检出|FP8 失败检出|BF16 成功误报|FP8 成功误报|',
        '|---|---|---|---|---|---|---|---|---|']
    for group in ['all','open','F']:
        for expert in ['all','asena','streamvln']:
            for arm in ('adaptive','fixed10'):
                matches=[r for r in rows if group in ('all',r['group']) and expert in ('all',r['expert']) and r['arm']==arm]
                v=metrics(matches)
                out['/'.join([group,expert,arm])]=v
                row=[group,expert,arm,f"{v['success']}/{v['n']} ({v['sr']:.1%})",f"{v['spl']:.6f}"]
                for field in ['failure_detections_alarm','success_alarms_alarm']:
                    m=v[field]
                    for name in ['bf16','fp8']:
                        row.append(f"{m[name]}/{m['n']} ({m[name]/m['n']:.1%})" if m['n'] else '暂无')
                lines.append('| '+' | '.join(row)+' |')
    with (HERE/'comparison.csv').open('w') as fh:
        writer=csv.DictWriter(fh,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (HERE/'comparison.json').write_text(json.dumps(out,indent=2)+'\n')
    (HERE/'comparison.md').write_text('\n'.join(lines)+'\n')
    print('FP8 and BF16 paired',len(rows))
if __name__=='__main__':compare()
