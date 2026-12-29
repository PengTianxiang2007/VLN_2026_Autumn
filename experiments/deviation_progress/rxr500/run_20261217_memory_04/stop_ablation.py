"""Use the actual M119 endpoint for the M39 masks. Its prompt only sees RGB, actions, original text."""
from report import score,save,HERE
from memory_effects import VARS,compare

def align():
    actual=score('confirm','M119')
    data={}
    for v in ['M39']+VARS:
        seq=score('confirm',v)
        joint=[]
        for base,x in zip(actual,seq,strict=True):
            assert all(base[k]==x[k] for k in ('key','success','calls','actions','spl','stop','expert'))
            assert base['calls']==base['transit']+base['stop'] # no single-check STOP in OpenNav
            first=x['first'] if x['early'] else x['actions'] if base['terminal'] else ''
            y=dict(x,first=first,alarm=int(first!=''),terminal=base['terminal'])
            if v=='M39':
                assert all(y[k]==base[k] for k in ('early','alarm','first','proof','goals','choices','forks'))
            joint.append(y)
        data[v]=joint
    return data

def summarise(data,method):
    out=[]
    for exp in ('all','asena','streamvln'):
        sample={v:[r for r in a if exp in ('all',r['expert'])] for v,a in data.items()}
        parent=next(iter(sample))
        for v,a in sample.items():
            result=compare(sample[parent],a)
            if v==parent:result['inputs_changed']=0
            name=method+v[len(parent):]
            row=dict(expert=exp,version=name,n=len(a),spl=round(sum(r['spl'] for r in a)/len(a),6),**result)
            for c,kind in enumerate(('fail','success')):
                part=[x for x in a if x['success']==c]
                row[kind]=len(part)
                for col in ('alarm','early'):
                    row[col+'_'+kind]=sum(x[col] for x in part)
            if exp=='all':print(name,row['alarm_fail'],row['alarm_success'],'early',row['early_fail'],row['early_success'])
            out.append(row)
    save(HERE/(method+'_memory_effects.csv'),out)
if __name__=='__main__':summarise(align(),'M119')
