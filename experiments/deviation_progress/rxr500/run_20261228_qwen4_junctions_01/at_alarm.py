"""Fork availability at the first alarm. Read the memory window order, not the cited frame time."""
from collections import Counter
from dev_report import HERE,OUT,load,write,timeline,FOLDER
from combine import qualify,which,SPLIT
import sys

def audit(v):
    rows=qualify(v)
    details=[]
    for tag,r in rows.items():
        if int(r['success']) or not int(r['alarm']):continue
        split=next(k for k in ('dev','valid','test') if tag in SPLIT[k])
        base=FOLDER[v] if v in FOLDER else OUT/which(v,split)/v
        d=load(base/tag/'result.json')
        w=timeline(d)
        idx=next(i for i,win in enumerate(w) if win['alarm'])
        assert w[idx]==d['first']
        def marks(group):
            return sorted({f['at'] for win in group for f in win.get('forks',[])})
        prior,now,all_points=marks(w[:idx]),marks(w[:idx+1]),marks(w)
        assert len(all_points)==int(r['records'])
        assert set(prior)<=set(now)<=set(all_points)
        status='报警前已有' if prior else '报警本轮首次存' if now else '报警以后首次存' if all_points else '全程无记录'
        info=lambda x:' '.join(map(str,x))
        details.append(dict(版本=v,轨迹=tag,分组=split,首次报警窗口结束步=w[idx]['end'],是否拟停=int(w[idx]['stop']),
                            拟停前报过警=int(r['early']),首次记录时间= status,报警前已有记录数=len(prior),
                            含报警当轮已有记录数=len(now),全程记录数=len(all_points),报警前帧号=info(prior),
                            报警当轮帧号=info(marks([w[idx]])),全程帧号=info(all_points)))
    return details

def count(v,ds,scope):
    n=len(ds)
    a,b,c=[sum(i[k]>0 for i in ds) for k in ('报警前已有记录数','含报警当轮已有记录数','全程记录数')]
    return dict(版本=v,口径=scope,失败且报警=n,报警前已有=a,含报警当轮已有=b,全程有记录=c,全程无记录=n-c,
                报警当轮首次存=b-a,报警以后首次存=c-b,报警前占比=f'{a/n:.1%}',含本轮占比=f'{b/n:.1%}',全程占比=f'{c/n:.1%}')

def run(dest,arms):
    path=HERE/dest
    totals=[]
    for v in arms:
        ds=audit(v)
        write(path/('at_alarm_'+v+'.csv'),ds)
        totals+=[count(v,ds,'全程'),count(v,[r for r in ds if r['拟停前报过警']],'拟停前报过警')]
    write(path/'at_alarm.csv',totals)
    print((path/'at_alarm.csv').read_text())
if __name__=='__main__':run(sys.argv[1],sys.argv[2:])
