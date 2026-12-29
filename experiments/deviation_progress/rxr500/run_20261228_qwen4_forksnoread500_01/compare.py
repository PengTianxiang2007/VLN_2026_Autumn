"""Pair original fixed-10, T with normal readback, and T without the prior fork."""
import csv,json
from collections import Counter
from pathlib import Path
from report import HERE,read,table,summarize

twin=HERE.with_name('run_20261228_qwen4_forkst500_01')
arms=['original','T','T_no_read']
src=table(twin/'full/paired.csv')+[r for r in table(HERE/'full/paired.csv') if r['variant']=='T_no_read']
assert len(src)==1500
rows={v:{r['tag']:r for r in src if r['variant']==v} for v in arms}
split=read(HERE/'split.json')
tags=split['all']
assert all(set(r)==set(tags) and len(r)==500 for r in rows.values())
for tag in tags:
    for key in ('success','spl','checks'):
        assert len({rows[v][tag][key] for v in arms})==1
panels={'all':tags,'open':[k for k in tags if k.startswith('open_')],'F':[k for k in tags if k.startswith('F_')],
        'outside_dev':[k for k in tags if k not in split['development']]}
report={}
for panel,ids in panels.items():
    result={v:summarize([rows[v][k] for k in ids]) for v in arms}
    for key in ('alarm','early'):
        for val,group in ((0,'failed'),(1,'successful')):
            changes=Counter((int(rows['T'][k][key]),int(rows['T_no_read'][k][key]))
                            for k in ids if int(rows['T'][k]['success'])==val)
            result.setdefault('switch_readback_off',{})[key+'_'+group]=dict(added=changes[0,1],removed=changes[1,0])
    report[panel]=result
for v in arms[1:]:
    report['all'][v]['inputs']=read(HERE/f'inputs_{v}.json')['totals']
(HERE/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
with (HERE/'paired_500.csv').open('w') as f:
    w=csv.writer(f)
    keys=('alarm','early','forks','choices')
    w.writerow(['tag','success','spl']+[v+'_'+key for v in arms for key in keys])
    for tag in tags:
        w.writerow([tag,rows['T'][tag]['success'],rows['T'][tag]['spl']]+[rows[v][tag][key] for v in arms for key in keys])
print(json.dumps(report['all'],indent=2))
