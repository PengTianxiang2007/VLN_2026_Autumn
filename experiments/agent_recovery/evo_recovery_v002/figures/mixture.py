"""Translate the heading interaction into gains against a fixed handoff."""
import csv
import json
from contexts import X,Y,DEST,plt,Line2D,INK,PALE,GRID,BLUE,TEAL,SIGNAL

def plot():
    data=X/'analysis'
    label='13/new'
    v=json.loads((data/'mixture_initial.json').read_bytes())[label]
    with (data/'mixture_weights_initial.csv').open() as f:
        rows=[q for q in csv.DictReader(f) if q['sample']==label]
    assert len(rows)==101 and v['d_aligned']==9 and v['d_side']==-10
    val=v['balanced_successes']
    fig=plt.figure(figsize=(11.6,5.5),facecolor='white')
    def txt(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def bar(y):
        fig.add_artist(Line2D([.04,.96],[y,y],transform=fig.transFigure,color=GRID,lw=.9))
    txt(.04,.946,'EVORECOVERYNAV    /    FROM AN INTERACTION TO A DECISION',8.6,TEAL,True)
    txt(.04,.883,'How much can a rule that knows the heading gain?',18.3,INK,True)
    txt(.04,.827,'Use history when aligned and a cold start when sideways. The same 41 tasks contribute both views.',10.65,PALE)
    bar(.783)
    txt(.04,.723,'A    Advantage over fixed inputs',11.5,INK,True)
    txt(.04,.676,'Success difference, percentage points',9.7,PALE)
    txt(.552,.723,'B    Equal weight on the two views',11.5,INK,True)
    txt(.552,.676,'Successes out of 82 continuations',9.7,PALE)
    ax=fig.add_axes([.084,.297,.38,.33])
    ax.set(xlim=(0,100),ylim=(0,13.4))
    ax.set_xticks([0,25,50,75,100],labels=['0%','25%','50%','75%','100%'])
    ax.set_yticks([0,3,6,9,12])
    ax.tick_params(axis='both',colors=PALE,labelsize=9,length=0,pad=5)
    for s in ax.spines.values():s.set_visible(False)
    for k in [0,3,6,9,12]:ax.axhline(k,color=GRID,lw=1 if not k else .6,zorder=0)
    ax.axvline(50,ls='--',color=PALE,lw=.8)
    for key,clr,at in [('label_over_two',BLUE,12.15),('label_over_three',TEAL,3.85)]:
        scores=[float(q[key]) for q in rows]
        ax.plot(range(len(rows)),scores,color=clr,lw=2.45)
        ax.scatter([50],[scores[50]],s=62,c=clr,ec='white',lw=1,zorder=4)
        ax.text(54,at,'+'+format(scores[50],'.1f'),fontsize=10.4,color=clr,fontweight='bold',va='center',
                bbox=dict(facecolor='white',edgecolor='none',pad=.6))
    ax.text(2,11.2,'Cold or history',color=BLUE,fontsize=9.6,fontweight='bold')
    ax.text(2,9.65,'Also allow repeat',color=TEAL,fontsize=9.6,fontweight='bold')
    txt(.271,.205,'Weight given to the aligned view',9.8,PALE,False,'center')
    xx=lambda amount:.705+(amount-32)/14*.21
    for k in [32,36,40,44]:
        fig.add_artist(Line2D([xx(k)]*2,[.263,.625],transform=fig.transFigure,color=GRID if k!=40 else '#91A8B2',lw=.8))
        txt(xx(k),.217,str(k),9,PALE,False,'center')
    for i,(k,name,c) in enumerate([('original','Cold',INK),('history','History',INK),('repeat','Repeat',INK),
                   ('label','True orientation',TEAL),('angle','Turn ≤ 45°',BLUE),('chosen','Pilot policy',SIGNAL)]):
        yy=.59-.059*i
        txt(.552,yy,name,9.9,c,k in ('label','angle','chosen'))
        fig.add_artist(Line2D([xx(val[k])],[yy+.008],transform=fig.transFigure,marker='o',lw=0,ms=8.2,
                      color=c,markeredgecolor='white',markeredgewidth=.7))
        txt(.944,yy,str(val[k]),10.25,c,True,'right')
    bar(.164)
    txt(.04,.105,'The true-orientation rule beats cold by 9 successes and repeat by just 4. Using the measured turn instead costs 1 net success.',9.8,INK,True)
    txt(.04,.049,'Additional StreamVLN group. The initial pilot learned from 41 other one-choice outcomes. The weights do not estimate deployment frequency.',9.25,PALE)
    fig.savefig(DEST/'mixture.pdf',metadata={'CreationDate':None})
    fig.savefig(DEST/'mixture.png',dpi=166)
    fig.savefig(Y/'figures/mixture.png',dpi=100)
    plt.close(fig)

if __name__=='__main__':plot()
