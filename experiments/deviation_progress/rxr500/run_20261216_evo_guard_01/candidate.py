from meter import loaded,save_csv,describe,summary
from plan import HERE
from policies import flow,signals
import sys

def metrics(group,versions,extra):
    data=loaded(group,extra)
    seen=[(info,h,list(flow(h,c,e))) for info,h,c,e in data]
    pack=[]
    for v,cuts in versions.items():
        scores=[(i,h,[signals(x,v) for x in seq]) for i,h,seq in seen]
        for cutoff in cuts:
            details=[describe(i,h,[m>=cutoff for m in values]) for i,h,values in scores]
            pack.append(dict(group=group,version=v,cut=cutoff,**summary(details)))
    return pack

if __name__=='__main__':
    phase=sys.argv[1]
    versions={61:[1],**{v:[1,1.5,2,2.5,3] for v in range(62,65 if phase=='end' else 69)}}
    needed=['end','repeat']+([] if phase=='end' else ['trail'])
    for g in sys.argv[2:]:
        stats=metrics(g,versions,needed)
        save_csv(HERE/f'{phase}_{g}.csv',stats)
        for r in stats:
            print(g,r['version'],r['cut'],*(r[k] for k in ['hit','alert','early_hit','early_alert']))
