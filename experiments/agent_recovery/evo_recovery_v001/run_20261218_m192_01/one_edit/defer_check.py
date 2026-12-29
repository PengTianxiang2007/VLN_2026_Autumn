"""Replay decisions that differ only. Refuse unobserved continuation or mismatched prefix."""
import sys
from h13 import HERE,Recovery,base,defer
sys.path.insert(0,str(HERE.parent))
from pairs import OUT,events,read,signature,trace

import csv,statistics
from types import SimpleNamespace
def compare(r):
    f=OUT/(r['run']+'-'+r['expert'])/('episode-'+r['episode'])
    b=OUT/r['base']/('episode-'+r['episode'])
    result=read(f/'result.json')
    first=next((d for d in result['decisions'] if d['option']!='A'),None)
    assert r['prefix_match']=='1'
    if not first or not defer(True,first['discarded'][0]!='stop',first['option']):
        return 'unchanged'
    end=first['effective_at']
    ev=events(f)
    assert signature(f,end,*trace(ev))==signature(b,end,*trace(events(b)))
    t=SimpleNamespace(frame=0,rows=[],image=lambda i:b/'rgb'/f'{i:04d}.png',event=lambda *a,**kw:None)
    def follow(t,job,frames,data,system,**fmt):
        from core.evo_recovery.structured_replay import prediction
        from replay import key,save
        dst=OUT/'one_edit'/'guard'/(key(t,job,frames,data,system,fmt)+'.json')
        if dst.exists():return read(dst)
        reply=prediction(port,b/'rgb',system,**fmt)(frames,data)
        save(dst,reply)
        return reply
    old=iter(e for e in ev if e['kind']=='inference' and e['frame']<=end)
    def ask(t,job,frames,data,system,**fmt):
        if t.frame>end:return follow(t,job,frames,data,system,**fmt)
        event=next(old)
        assert (event['job'],event['data'],event['frames'])==(job,data,frames)
        return event
    m=base.LiveMonitor(t,result['instruction'],ask)
    c=Recovery(m,ask,SimpleNamespace(options=('B','C')),24)
    for e in events(b):
        if e['kind']=='observation':
            t.frame=e['frame'];t.rows.append(e);t.left=e['budget']
        if e['kind']!='proposal':continue
        p=e['plan']
        reviews=m.check(p)
        if reviews:
            lock=c.lock(p,reviews)
            if not lock['release']:
                assert t.frame==end
                draft=c.draft(p,reviews,lock['target'],[])
                proposals={a['option']:a['plan'] for a in ev if a['kind']=='proposal' and a['option']!='native' and a['frame']==end}
                assert c.choose(p,reviews,lock['target'],[],draft,proposals)=='A' and c.waiting
        if t.frame==end:assert c.waiting
    assert next(old,None) is None
    return 'defer'
def check():
    rows=list(csv.DictReader((HERE.parent/'H9_development.csv').open()))
    for row in rows:
        row['guard']=compare(row)
        same=row['guard']=='unchanged'
        row['H13']=int(row['after' if same else 'before'])
        row['H13_spl']=float(row['spl' if same else 'base_spl'])
        if not same:print('verified defer',row['expert'],row['episode'])
    print(sum(x['H13'] for x in rows),len(rows),statistics.mean(x['H13_spl'] for x in rows))
    with (HERE/'H13_replay.csv').open('x') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

if __name__=='__main__':
    from core.evo_recovery.service import local_server
    from urllib.parse import urlparse
    dst=OUT/'one_edit'/'guard'
    dst.mkdir(exist_ok=True)
    (dst/sys.argv[1]).mkdir()
    with local_server(1,'route53-qwen27b',dst/sys.argv[1],kv_bytes=10*1024**3,max_seqs=14,eager_read=True) as url:
        port=urlparse(url).port
        check()
