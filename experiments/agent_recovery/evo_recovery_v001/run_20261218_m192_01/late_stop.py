"""If motion alarms are released, would a later proposed STOP still be flagged? Dev-only."""
import sys
from types import SimpleNamespace
from replay import OUT, HERE, Reuse, LiveMonitor, key, native_folder, save
from pairs import read, events, EXPERTS, write
from core.evo_recovery.m192_client import LocalReader

def follow(reader, expert, eid):
    base=native_folder(expert,eid)
    raw=read(OUT/'frozen'/(expert+'-'+eid)/'result.json')
    proof=raw['first']
    if not proof or proof['stop']:
        return
    dst=OUT/'late-stop'/(expert+'-'+eid+'.json')
    if dst.exists():
        return read(dst)
    t=SimpleNamespace(frame=0,rows=[],image=lambda i:base/'rgb'/f'{i:04d}.png',event=lambda *a,**kw:None)
    use=Reuse(reader)
    def ask(trace,job,frames,data,system,**fmt):
        answer=use(trace,job,frames,data,system,**fmt)
        k=key(trace,job,frames,data,system,fmt)
        address=OUT/'same_query'/(k+'.json')
        if not address.exists():
            save(address,answer)
        return answer
    live=LiveMonitor(t,raw['memory']['progress']['instruction'],ask)
    alerts=[]
    for event in events(base):
        if event['kind']=='observation':
            t.frame=event['frame']
            t.rows.append(event)
        if event['kind']=='proposal' and live.check(event['plan']):
            alerts.append(t.frame)
    assert alerts[0]==proof['end']
    a=live.memory['progress'].get('arrival') or {}
    row=dict(expert=expert,episode=eid,first=alerts[0],n=len(alerts),stage=a.get('stage'),
             stop_alarm=bool(live.memory['temporal'][-1]['stop'] and live.memory['temporal'][-1]['alarm']))
    save(dst,row)
    print(row,flush=True)
    return row

if __name__=='__main__':
    (OUT/'late-stop').mkdir(exist_ok=True)
    rows=[]
    with LocalReader(sys.executable,int((OUT/sys.argv[1]/'port').read_text())) as reader:
        for expert in EXPERTS:
            for eid in (HERE/('dev-alerts-'+expert+'.txt')).read_text().split():
                record=follow(reader,expert,eid)
                if record:
                    score=read(native_folder(expert,eid)/'result.json')
                    rows.append(dict(record,success=score['success']))
    write(HERE/'late_stop.csv',rows)
