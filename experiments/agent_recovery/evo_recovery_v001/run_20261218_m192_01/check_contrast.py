"""Verify the single change in the two ASENA history comparisons after scoring."""
from pairs import HERE, OUT, events, read, trace, signature, write

out=[]
for eid in (HERE/'adopted-reference.txt').read_text().split():
    a,b=[OUT/(tag+'-asenavln')/('episode-'+eid) for tag in ('h4-dev','contrast')]
    r,s=read(a/'result.json'),read(b/'result.json')
    idx=next(i for i,d in enumerate(r['decisions']) if d['option']=='D')
    d,c=r['decisions'][idx],s['decisions'][idx]
    at=d['effective_at']
    assert c['option']=='C' and all(c[k]==d[k] for k in ('target','effective_at','prefix','budget'))
    assert c['expert_input']['instruction']==d['expert_input']['instruction']
    assert not c['expert_input']['history'] and d['expert_input']['history']
    aa,bb=events(a),events(b)
    assert signature(a,at,*trace(aa))==signature(b,at,*trace(bb))
    def offered(trajectory):
        return [e['plan'] for e in trajectory if e['kind']=='proposal'
                and e['frame']==at and e['option'] in ('C','D')]
    assert offered(aa)==offered(bb)
    row=dict(episode=eid,frame=at,seed=r['seed'],instruction=c['expert_input']['instruction'],
             reference=d['expert_input']['history'][0],prefix_match=True)
    for label,arm,decision in [('D',r,d),('C',s,c)]:
        row[label+'_first_actions']=' '.join(decision['predicted_chunk'])
        row[label+'_success']=arm['success']
        row[label+'_spl']=arm['spl']
        row[label+'_steps']=arm['steps']
    print(eid,at,row['reference'],row['D_success'],row['C_success'],row['D_steps'],row['C_steps'])
    out.append(row)
write(HERE/'D_vs_C.csv',out)
