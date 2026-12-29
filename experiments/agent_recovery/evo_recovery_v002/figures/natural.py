"""Task-level agreement after actual deviation alarms, before the independent window audit."""
import csv
from matplotlib.patches import Rectangle
from contexts import X,Y,DEST,plt,Line2D,INK,PALE,TEAL,SIGNAL,GRID,BLUE

def main():
    with (X/'run_20261226_40_alignment/paired.csv').open() as f:
        data=[r for r in csv.DictReader(f) if r['stationary']=='1' and r['alternative']=='1']
    assert len(data)==47 and len(set(q['eid'] for q in data))==47
    groups=[('Development',('first','second')),('OpenNav-100',('open',)),('Other R2R',('transfer',))]
    g=[(name,sorted((v for v in data if v['block'] in tags),key=lambda v:(v['scene'],int(v['eid'])))) for name,tags in groups]
    assert [len(v) for _,v in g]==[13,20,14]
    def delta(r,a,b):return int(r[b])-int(r[a])
    changes=sum(bool(delta(q,'P','H') or delta(q,'B','V')) for q in data)
    assert changes==26 and sum(delta(q,'P','H')*delta(q,'B','V')<0 for q in data)==4
    fig=plt.figure(figsize=(11.8,6.1),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left',v='baseline'):
        fig.text(x,y,s,fontsize=size,weight='bold' if b else 'normal',color=c,ha=ha,va=v)
    def line(y,x=.042,w=.916,c=GRID,lw=.8):
        fig.add_artist(Line2D([x,x+w],[y,y],transform=fig.transFigure,color=c,lw=lw))
    def rect(x,y,w,h,c):
        fig.add_artist(Rectangle((x,y),w,h,transform=fig.transFigure,facecolor=c,lw=0))
    text(.042,.95,'EVORECOVERYNAV     /     ACTUAL REWINDS',9,TEAL,True)
    text(.042,.878,'After the robot returns, context can still change the outcome',18.1,INK,True)
    text(.042,.826,'Each column follows one task. The detector fired off the route, the robot came back, and the goal was still at least 3 m away.',10,PALE)
    left=.240
    w=.0128
    gap=.016
    x=left
    text(.042,.741,'47 tasks',10.3,INK,True)
    text(.955,.741,'Successes',9.3,PALE,True,'right')
    for name,rr in g:
        cx=x+w*len(rr)/2
        text(cx,.741,f'{name}  ({len(rr)})',9.5,INK,True,'center')
        line(.717,x,len(rr)*w,c=INK,lw=1.1)
        x+=w*len(rr)+gap
    labels=[('A','Native expert',.665),('D','Restart at alarm',.613),
            ('B','Cold',.49),('V','Earlier images',.438),
            ('P','Cold',.312),('H','Earlier images',.26)]
    text(.042,.542,'At the last return step',9.4,BLUE,True)
    text(.042,.365,'After restoring heading',9.4,BLUE,True)
    for a,label,y in labels:
        text(.042,y,label,10,INK,False,'left','center')
        n=sum(int(q[a]) for q in data)
        text(.951,y,f'{n} / 47',10.5,INK,True,'right','center')
        x=left
        for name,rr in g:
            for row in rr:
                rect(x+.0007,y-.020,.0114,.040,TEAL if row[a]=='1' else '#e0e7eb')
                if a in ('V','H'):
                    diff=delta(row,'B' if a=='V' else 'P',a)
                    if diff:rect(x+.001,y-.033,.0108,.007,BLUE if diff==1 else SIGNAL)
                x+=w
            x+=gap
    line(.195)
    entries=[(.042,'Success',TEAL),(.175,'Failure','#e0e7eb'),(.301,'Gained with earlier images',BLUE),(.625,'Lost with earlier images',SIGNAL)]
    for x,label,c in entries:
        rect(x,.141,.012,.021,c)
        text(x+.019,.141,label,9.6,INK)
    text(.042,.080,'26 of 47 tasks changed outcome at one or both headings.',10.6,INK,True)
    text(.042,.036,'Within each heading both starts get the same view and remaining budget. The two headings can cost different numbers of actions.',9.3,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('natural.'+ext),dpi=220)
    fig.savefig(Y/'figures/natural.png',dpi=100)
    plt.close(fig)
    with (X/'figures/natural_order.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['column','cohort','eid','seed','scene','native','D','B','V','P','H'])
        j=0
        for name,rr in g:
            for r in rr:
                j+=1
                w.writerow([j,name,r['eid'],r['seed'],r['scene'],*(r[k] for k in 'ADBVPH')])


if __name__=='__main__':main()
