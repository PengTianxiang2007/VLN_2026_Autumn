from source import *
def documents(row):
    i=row['episode']
    d,_=pair(i)
    r=result(d)
    eng={i:r['instruction']}
    changes=[]
    releases=[]
    forks=set()
    for ev in r['decisions']:
        a=ev['effective_at']
        seen=ev['observed_at']
        folder=d/ev['alarm']
        review=read(folder/'review.json')
        views=sorted({f[0] for f in review['frames']})
        if ev['option']=='A':
            releases.append(dict(a=a,seen=seen,support=views))
            continue
        hand=read(folder/'handoff.json')
        choice=ev['choice']
        assert hand['instruction']==ev['expert_input']['instruction'] and hand['choice']==choice
        id=i+'.'+str(len(changes)+1)
        eng[id]=hand['instruction']
        eng[id+'r']=choice['branch']
        b=ev['handoff_at']
        def cmd(acts):return ''.join(dict(forward='F',left='L',right='R',stop='X')[r] for r in acts)
        moves=cmd([q['action'] for q in ev['moves']])
        assert len(moves)==b-a and a<=choice['frame']<=b
        obs=lines(folder/'recovery/context.jsonl') if (folder/'recovery/context.jsonl').is_file() else []
        stages={stage:[f for o in obs if o.get('stage')==stage and o.get('tool')=='observe' for f in o['result'].get('frames',[])] for stage in ['select','execute']}
        changes.append(dict(id=id,a=a,b=b,at=choice['frame'],seen=seen,kind='EC' if ev['strategy']=='takeover' else 'C',
              why=choice['reason'],fork=choice['fork_frame'],before=cmd(ev['discarded']),after=cmd(ev.get('predicted_chunk',[])),
              moves=moves,support=views,stages=stages,until=ev['until'],seconds=round(ev['control_seconds'],1)))
    return eng,changes,releases
if __name__=='__main__':
    english={}
    for r in select():
        eng,ev,rel=documents(r);english.update(eng)
    dump(DEST/'english.json',english)
    print(len(english),sum(len(v.split()) for v in english.values()))
