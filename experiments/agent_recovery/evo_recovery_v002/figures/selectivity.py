"""Paired collateral cost of the first intervention on training trajectories."""
import csv
from collections import Counter
from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,Line2D


def data():
    with (X/'analysis/population_train.csv').open() as f:r=list(csv.DictReader(f))
    assert all(q['matched']=='1' for q in r)
    groups=[]
    for title,labels in [('Never >1 m away',{'never_left'}), ('Return near goal',{'near'}),
                         ('Return with work left',{'ready'}), ('Over budget',{'budget','budget_for_yaw'})]:
        g=[q for q in r if q['status'] in labels]
        a=[q for q in g if int(q['alarm'])]
        s=Counter((q['native'],q['live']) for q in a)
        assert all(q['native']==q['live'] for q in g if not int(q['alarm']))
        groups.append((title,len(g),len(a),sum(int(q['physical']) for q in a),s['0','1'],s['1','0']))
    assert [sum(v) for v in list(zip(*groups))[1:]]==[1536,202,175,35,44]
    assert [q[-2]-q[-1] for q in groups]==[-26,5,14,-2]
    return groups


def main():
    groups=data()
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.4,5.15),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.85))
    text(.043,.948,'EVORECOVERYNAV     /     WHERE INTERVENTION HELPED',8.8,TEAL,True)
    text(.043,.861,'26 losses on paths that stayed within 1 m of the route',19.2,INK,True)
    text(.043,.797,'We compare a single intervention with the same expert left in control. Rows use its full, uninterrupted trajectory.',10.8,PALE)
    text(.043,.703,'Native trajectory',10.,INK,True)
    for x,s in [( .266,'Tasks'),(.361,'Alarms'),(.453,'Rewinds'),(.910,'Net')]:
        text(x,.703,s,10.,INK,True,'center')
    text(.665,.703,'Lost',10.,SIGNAL,True,'right')
    text(.686,.703,'Gained',10.,TEAL,True)
    line(.672)
    ax=fig.add_axes([.508,.234,.337,.426])
    ax.set(xlim=(-33,33),ylim=(0,4))
    ax.axis('off')
    for x in (-20,-10,0,10,20):
        ax.axvline(x,c=PALE if x==0 else GRID,lw=1 if x==0 else .55,zorder=0)
    for k,(title,total,alarm,rewind,gain,loss) in enumerate(groups):
        y=3.5-k
        v=.234+.426*y/4-.0125
        net=gain-loss
        text(.043,v,title,10.6,INK,True)
        for x,i in zip((.266,.361,.453),(total,alarm,rewind)):
            text(x,v,f'{i:,}',10.7,INK,False,'center')
        for val,c,d in [(-loss,SIGNAL,-1),(gain,TEAL,1)]:
            ax.barh(y,val,height=.46,color=c)
            ax.text(val+1.45*d,y,str(abs(val)),fontsize=10.8,color=c,fontweight='bold',
                    va='center',ha='right' if d<0 else 'left')
        text(.910,v,f'{net:+d}'.replace('-','−'),11.2,TEAL if net>0 else SIGNAL,True,'center')
    line(.221)
    text(.043,.161,'1,536 training routes',10.8,INK,True)
    text(.289,.161,'202 alarms',10.8,INK,True)
    text(.444,.161,'175 rewinds',10.8,INK,True)
    text(.635,.161,'44 lost',10.8,SIGNAL,True,'right')
    text(.693,.161,'35 gained',10.8,TEAL,True)
    text(.91,.161,'−9',11.2,SIGNAL,True,'center')
    text(.043,.091,'After a departure, we classify a route by a separate reference-assisted return. Near means less than 3 m from the goal.',9.9,PALE)
    text(.043,.037,'The agent never receives these labels. Deployed alarms can come before, during or after a geometric departure.',9.9,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('selectivity.'+ext),dpi=220)
    fig.savefig(Y/'figures/selectivity.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':main()
