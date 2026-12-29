"""Scale of a replacement proposal at the moving alarm boundary."""
import csv,json
from statistics import median
from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,Line2D
from matplotlib.patches import Rectangle


def main():
    src=X/'analysis'
    d=json.loads((src/'leverage44.json').read_bytes())['all']
    with (src/'leverage44.csv').open() as f:rows=sorted(csv.DictReader(f),key=lambda x:float(x['need']))
    q=d['within']['n']
    assert d['n']==len(rows)==141 and q==13 and d['all']['lower']==16
    assert sum(int(r['clear']) for r in rows)==1 and d['windows']=={'3':141}
    assert {r['eid'] for r in rows if int(r['clear'])}=={'5889'}
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.5,5.12),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha,va='center')
    def line(y,l=.043,r=.956):fig.add_artist(Line2D([l,r],[y,y],transform=fig.transFigure,color=GRID,lw=.85))
    text(.043,.944,'EVORECOVERYNAV     /     TESTING A NEW PROPOSAL',8.9,TEAL,True)
    text(.043,.862,'Why did only one alarm clear?',19.,INK,True)
    text(.043,.799,'A new plan can change the most recent score. The previous two scores still count toward the decision.',10.9,PALE)
    line(.753)
    text(.043,.693,'Score decrease needed to clear the alarm',11.,INK,True)
    ax=fig.add_axes([.083,.295,.441,.336])
    arr=[float(r['need']) for r in rows]
    xs=range(1,len(arr)+1)
    ax.set(xlim=(0,142),ylim=(-.08,4.61))
    ax.set_xticks([1,35,70,105,141])
    ax.set_yticks([0,1,2,3,4])
    ax.grid(axis='y',color=GRID,lw=.68,alpha=.88)
    ax.tick_params(axis='both',labelsize=9.15,length=0,pad=5,colors=PALE)
    for edge in ax.spines.values():edge.set_visible(False)
    ax.fill_between(xs,0,arr,step='mid',color=BLUE,alpha=.107)
    ax.axhline(d['training_max'],color=SIGNAL,lw=1.5,ls=(0,(3,2)))
    ax.step(xs,arr,where='mid',color=BLUE,lw=2.)
    ax.scatter(71,arr[70],edgecolor='white',color=BLUE,s=37,zorder=10)
    ax.annotate(f"Median  {median(arr):.3f}",xy=(71,arr[70]),xytext=(31,2.25),
      arrowprops=dict(arrowstyle='-',color=BLUE,shrinkB=6),fontsize=9.8,color=BLUE,fontweight='bold')
    ax.annotate('Largest observed decrease  0.125',xy=(6,.125),xytext=(4,3.84),
      arrowprops=dict(arrowstyle='-',color=SIGNAL,shrinkB=2),fontsize=9.8,color=SIGNAL,fontweight='bold')
    text(.305,.202,'Alarm rank by required decrease',9.7,PALE,False,'center')
    text(.57,.693,'141 changes to the proposed actions',11.,INK,True)
    text(.57,.625,'128 required more than the largest decrease',10.,PALE)
    text(.57,.583,'seen anywhere on these training examples.',10.,PALE)
    text(.57,.497,'Of the 13 within that range',10.7,INK,True)
    colors=[PALE]*d['within']['fixed']+[SIGNAL,TEAL]
    for i,c in enumerate(colors):
        fig.add_artist(Rectangle((.57+i*.0296,.402),.024,.049,facecolor=c,edgecolor='none',
                        alpha=.65 if i<11 else .96,transform=fig.transFigure))
    for x,n,label,c in [(.57,'11','unchanged',PALE),(.739,'1','higher',SIGNAL),(.849,'1','lower',TEAL)]:
        text(x,.357,n,10.5,c,True)
        text(x+(.028 if n=='11' else .018),.357,label,9.8,c)
    text(.57,.274,'The one decrease cleared the alarm.',10.6,TEAL,True)
    text(.57,.224,'Task 5889   /   rolling mean  2.542 → 2.500',9.9,PALE)
    line(.152)
    text(.043,.104,'Raw score',10.1,INK,True)
    text(.146,.104,'106 unchanged, 19 higher and 16 lower. Within a three-score mean, a drop of 0.125 shifts risk by 0.042.',9.8,PALE)
    text(.043,.045,'Only alarms with a feasible rewind and distinct, scorable plans are shown. The observed maximum is descriptive.',9.6,PALE)
    for ext in ['pdf','png']:fig.savefig(DEST/('reconsider.'+ext),dpi=220)
    fig.savefig(Y/'figures/reconsider.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':main()
