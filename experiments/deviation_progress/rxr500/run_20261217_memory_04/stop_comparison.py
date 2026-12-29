"""For an identical confirmed transit memory, keep all terminal alternatives pre-specified."""
import contextlib,io
from report import HERE,read,score,save
from interval_replay import runtime
from last_conflict import compare

DESCRIPTIONS={
    'M39':'全程及最后转向，统一二元审核和原门槛',
    'M119':'统一询问最后接近过程',
    'M51':'统一判断路线阶段，A 直接报警',
    'M80':'统一判断路线阶段，A 直接放行',
    'M120':'统一判断路线阶段，只有 A 复核距离',
    'M172':'上次冲突时看全程，否则问阶段，A 不报',
    'M170':'上次冲突和阶段 A 均用全程二元审核',
    'M168':'上次冲突看全程，其余问阶段，A 复核距离',
}

def build():
    with contextlib.redirect_stdout(io.StringIO()):
        compare('confirm',[runtime.BASE],save_as=runtime.VERSION+'_fixed')
    rows=read(HERE/('pending_'+runtime.VERSION+'_fixed.csv'))
    keep=[]
    for label,desc in DESCRIPTIONS.items():
        for r in rows:
            if r['stop']!=label:continue
            keep.append(dict(description=desc,**r))
            if r['expert']=='all':
                print(label,r['alarm_hit'],r['alarm_alert'],r['extra'])
            if label in ('M39','M168','M120'):
                method={'M39':'M190','M168':'M191','M120':'M192'}[label]
                recs=[x for x in score('confirm',method) if r['expert'] in ('all',x['expert'])]
                assert len(recs)==int(r['n'])
                assert sum(x['calls'] for x in recs)==int(r['calls'])
                for flag,field in ((0,'hit'),(1,'alert')):
                    assert sum(x['alarm'] for x in recs if x['success']==flag)==int(r['alarm_'+field])
    assert len(keep)==len(DESCRIPTIONS)*3
    save(HERE/'stop_comparison.csv',keep)

if __name__=='__main__':build()
