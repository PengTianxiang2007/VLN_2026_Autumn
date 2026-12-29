"""Development-only error examples. Align the alarm at the actual check index."""
from report import *
from trials import folder

def load(phase,v,g,k):
    assert phase in ('dev','screen','larger')
    if v=='M16' and phase!='larger':
        src=folder(phase=='dev',g,k)
    else:
        src=OUT/(v+'_'+phase)/(g+'_'+k)
    return json.loads((src/'result.json').read_text())['memory']

def differences(phase,v,base,category,cap=3):
    assert phase in ('dev','screen','larger')
    cases=score(phase,v)
    pairs=score(phase,base)
    n=0;keys=[]
    for a,b in zip(cases,pairs):
        if not {'miss':not a['success'] and not a['alarm'],
                'late':not a['success'] and not a['early'] and b['early'],
                'gain':not a['success'] and a['alarm'] and not b['alarm'],
                'fp':a['success'] and a['early'] and not b['early'],
                'allfp':a['success'] and a['early'],
                'stop':not a['success'] and a['terminal'] and not a['early']}[category]:continue
        g=a['group'];k=a['key']
        keys.append((g,k))
        if n>=cap:continue
        n+=1
        m=load(phase,v,g,k)
        print(g,k,'baseline first',b['first'],'own first',a['first'],m['progress']['instruction'][:510])
        tx=[x for x in m['temporal'] if not x['stop']]
        i=next((i for i,r in enumerate(tx) if r['end']==(b['first'] if category=='late' else a['first'])),len(tx)-1)
        for r in tx[max(i-2,0):i+2]:
            print(r['end'],r['verdict'],len(r['proof']),'/',a['goals'],r['fact'][:120])
    print(category,len(keys))
if __name__=='__main__':differences(*sys.argv[1:5],int(sys.argv[5]) if len(sys.argv)>5 else 3)
