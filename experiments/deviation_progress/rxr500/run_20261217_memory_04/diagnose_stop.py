"""Look at last *pre-STOP* conflicts on complete OpenNav diagnostics only."""
from report import *
from inspect_dev import load

def collect(phases,v):
    assert all(p in ('dev','screen','larger') for p in phases)
    data=[]
    for phase in phases:
        for (g,k,c),r in zip(panel(phase),score(phase,v)):
            assert (g,k)==('open',r['key'])
            m=load(phase,v,g,k)
            t=m['temporal']
            if not r['stop'] or len(t)<2:continue
            rows=replay(sources.DATA['open'],k,c)
            last=t[-2]
            n=len(m['progress']['goals'])
            data.append(dict(**r,pre=last['verdict'],last_off=last['verdict']=='off',
                  whole_no=rows[-1]['margin']>0,covered=len(last['proof'])>=n,
                  still=len(last['proof'])<n-1))
    return data

if __name__=='__main__':
    z=collect(sys.argv[1].split('+'),sys.argv[2])
    for outcome in (0,1):
        for already in (1,0):
            a=[x for x in z if x['success']==outcome and x['alarm']==already]
            print('success',outcome,'alarm',already,len(a),'last',sum(x['last_off'] for x in a),
                  'No',sum(x['whole_no'] for x in a),'both',sum(x['whole_no'] and x['last_off'] for x in a),
                  'all goals',sum(x['covered'] for x in a),'unfinished',sum(x['still'] for x in a))
