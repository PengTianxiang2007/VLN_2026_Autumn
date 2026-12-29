"""Cumulative successful stops and paired outcomes with the same eight slots."""
from contexts import X,Y,DEST,INK,PALE,GRID,TEAL,BLUE,SIGNAL,plt,Line2D
from collections import Counter
from matplotlib.patches import Rectangle
import csv

def records(name):
    p=X/'run_20261227_49_stopping'/('followup_'+name+'.csv')
    with p.open() as f:return list(csv.DictReader(f))


def main():
    raw=records('arms')
    pairs=records('paired')
    assert len(raw)==318 and len(pairs)==106
    assert all(r['study']=='37' for r in raw)
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.55,5.6),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(y,x=.04,z=.957):fig.add_artist(Line2D([x,z],[y,y],transform=fig.transFigure,c=GRID,lw=.86))
    text(.04,.947,'EVORECOVERYNAV     /     WHAT THE REPEATED VIEW MISSES',8.8,TEAL,True)
    text(.04,.875,'Earlier views help the expert stop inside the goal region',18.6,INK,True)
    text(.04,.817,'All 106 handoffs use the full instruction and the same return controller. A successful stop is possible immediately in 43 cases.',10.6,PALE)
    line(.78)
    text(.04,.715,'A    Successful stops within 32 actions',11.7,INK,True)
    text(.04,.664,'Only the 43 handoffs already inside the goal radius',9.65,PALE)
    ax=fig.add_axes([.075,.29,.346,.32])
    ax.set_ylim(-2,43)
    ax.set_xlim(0,34)
    ax.set_xticks([0,4,8,12,16,20,24,28,32])
    ax.set_yticks([0,10,20,30,40])
    ax.set_xlabel('Actions since handoff',fontsize=9.45,color=PALE,labelpad=5)
    ax.grid(axis='y',lw=.65,color=GRID)
    ax.axvline(16,ls=(0,(3,3)),lw=.9,c=PALE)
    ax.tick_params(length=0,labelsize=9.2,colors=PALE,pad=5)
    for s in ax.spines.values():s.set_visible(False)
    for label,key,c,pt in [('Earlier images','prefix',TEAL,(18,28)),
                           ('Repeated view','repeat',SIGNAL,(18,13)),('Cold start','cold',BLUE,(6,5))]:
        g=[q for q in raw if q['near']=='1' and q['arm']==key]
        series=[sum(r['success']=='1' and int(r['after'])<=t for r in g) for t in range(33)]
        assert len(g)==43 and series[16]==sum(int(r['ok16']) for r in g)
        ax.step(range(33),series,where='post',c=c,lw=2.35,ls='-' if key!='cold' else (0,(3,1)),zorder=2)
        ax.text(*pt,label,fontsize=9.35,fontweight='bold',ha='left',c=c)
        ax.text(33.1,series[-1],str(series[-1]),color=c,size=9.7,weight='bold',va='center')
        ax.scatter(16,series[16],s=32,ec='white',lw=.75,fc=c,zorder=3)
    text(.486,.715,'B    Paired outcomes at the full action budget',11.7,INK,True)
    for col,(near,head,n) in enumerate([('1','Inside 3 m',43),('0','At least 3 m away',63)]):
        g=[r for r in pairs if r['near']==near]
        assert len(g)==n
        freq=Counter((int(x['prefix']),int(x['repeat'])) for x in g)
        x=.565+col*.226
        text(x+.078,.653,head+'   ·   '+str(n),10.25,INK,True,'center')
        text(x+.078,.595,'Repeated view',9.65,PALE,False,'center')
        for i,a in enumerate(['Fail','Success']):
            text(x+.039+.078*i,.548,a,8.85,PALE,False,'center')
        for j in range(2):
            y=.411-.121*j
            if not col:text(x-.011,y+.047,['Success','Fail'][j],9.,PALE,False,'right')
            for i in range(2):
                val=freq[1-j,i]
                c=TEAL if i==j==0 else SIGNAL if i==j==1 else '#eaf0f2'
                fig.add_artist(Rectangle((x+.078*i,y),.076,.117,ec='white',fc=c,transform=fig.transFigure))
                text(x+.038+.078*i,y+.043,str(val),15.1,'white' if i==j else INK,True,'center')
        net=freq[1,0]-freq[0,1]
        assert net==(29 if not col else 4)
        text(x+.078,.229,f'+{net} / {n}     +{100*net/n:.1f} pp',10.5,TEAL,True,'center')
    fig.text(.481,.407,'Earlier images',ha='center',va='center',rotation=90,color=PALE,fontsize=9.4)
    line(.167)
    text(.04,.116,'By step 16, the expert stopped successfully in 35 cases with earlier images and 3 with a repeated view. Only one stop was immediate.',9.9,INK)
    text(.04,.067,'Green cells show wins unique to earlier images. Orange cells show wins unique to repetition. The distance groups contain different tasks.',9.45,PALE)
    text(.04,.025,'The paired differences are +67.4 and +6.3 percentage points. Two-sided building tests give p = 0.002 and p = 0.469, respectively.',9.45,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('stop_repeat.'+ext),dpi=220)
    fig.savefig(Y/'figures/stop_repeat.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':main()
