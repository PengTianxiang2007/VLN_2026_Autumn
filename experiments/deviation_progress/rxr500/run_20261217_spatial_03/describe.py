"""Inspect OpenNav development-only visual alignment by window, not final decisions."""
from bridge import cohort,sources,phrases,stream,OUT,PARENT
import numpy as np
import csv

def main():
    labels={r['key']:r for r in csv.DictReader(open(PARENT/'support_cases_open.csv')) if r['version']=='M13'}
    rows=[]
    for key,c,m,b in stream('open'):
        with np.load(OUT/'text/open'/(key+'.npz')) as bank:
            texts=list(bank['labels'])
            targets=[x for x in phrases(c['instruction']) if x['goal']]
            i=[texts.index(x['label']) for x in targets]
            with np.load(sources.DEST/'features/open'/(key+'.npz')) as image:
                sim=(image['features']@bank['vectors'][i].mean(1).T)*bank['scale']+bank['bias']
                ids=image['ids']
        adv=np.array([v['advanced'] for v in m['visits']])
        if not targets:continue
        assert list(ids)==[v['frame'] for v in m['visits']]
        score=sim.max(1)
        here=score[adv>=adv[-1]-4].max()
        prev=score[adv<adv[-1]-4].max(initial=-100)
        moved=adv[-1]-adv[score.argmax()]
        label=labels[key]
        r=[int(label['success']),int(label['alarm']),score[-1],here,score.max(),moved,here-score[0],here-prev]
        rows.append(r)
        if r[0]==r[1]:
            print('error',key,*[round(float(z),1) for z in r[:7]],'/'.join(x['label'] for x in targets))
    a=np.array(rows)
    for s in [0,1]:
        for f in [0,1]:
            sub=a[(a[:,0]==s)&(a[:,1]==f)]
            print('success,alarm,n',s,f,len(sub))
            print('current recent peak moved delta gap')
            print(np.round(np.quantile(sub[:,2:],[.2,.5,.8],0),2))
if __name__=='__main__':main()
