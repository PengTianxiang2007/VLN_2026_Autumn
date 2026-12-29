"""Position by instruction after a shared real departure. Count each route once."""
from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,Line2D
import csv,json
from collections import Counter
from matplotlib.patches import Rectangle

SOURCE=X/'run_20261226_38_semantic'


def main():
    v=json.loads((SOURCE/'summary.json').read_bytes())['all']
    with (SOURCE/'paired.csv').open() as src:rows=list(csv.DictReader(src))
    assert v['n']==len(rows)==86
    assert v['prefix']['interaction']['scenes']==9
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.4,5.7),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha,va='center')
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.85))
    text(.043,.948,'EVORECOVERYNAV     /     THE LANGUAGE AT HANDOFF',8.9,TEAL,True)
    text(.043,.871,'One departure, two returns, two remaining instructions',19.,INK,True)
    text(.043,.815,'On each of 86 routes the robot walked to an earlier or later point. Each suffix was used at both positions.',10.9,PALE)
    line(.771)
    text(.043,.722,'Where control returns',10.8,INK,True)
    for j,label in enumerate(['Early text','Late text','Full text']):
        text(.273+.119*j,.722,label,10.4,INK,True,'center')
    text(.627,.722,'Extra successes from matching',10.8,INK,True)
    text(.627,.681,'Routes by difference across two positions',9.2,PALE)
    for k,(name,key) in enumerate([('Earlier images','prefix'),('Cold restart','original')]):
        d=v[key]
        b=.626-.23*k
        text(.043,b-.042,name,11,INK,True)
        for i,(who,pos) in enumerate([('Early','early'),('Late','late')]):
            y=b-.094*i
            text(.202,y,who,9.3,PALE,False,'right')
            for j,z in enumerate(['early','late','full']):
                c=TEAL if z==pos else PALE if z=='full' else BLUE
                xl=.273+.119*j
                fig.add_artist(Rectangle((xl-.054,y-.043),.108,.086,facecolor=c,edgecolor='none',
                                         alpha=.100 if z!=pos else .136,transform=fig.transFigure))
                u=d[pos+'_'+z]
                text(xl,y+.013,f"{u['success']} / 86",10.8,c,True,'center')
                text(xl,y-.019,f"{u['sr']:.1%}",8.8,c,False,'center')
        a=Counter(int(round(2*float(r[key+'_gain']))) for r in rows)
        assert set(a)<=set(range(-2,3)) and sum(j*n for j,n in a.items())==d['paired']['success']-d['swapped']['success']
        assert a[0]==d['interaction']['ties']
        ax=fig.add_axes([.618,b-.145,.338,.184])
        ax.set(ylim=(0,77),xlim=(-2.5,2.5))
        ax.axis('off')
        ax.axhline(0,color=GRID,lw=1.5)
        for j in range(-2,3):
            vj=a[j]
            color=SIGNAL if j<0 else PALE if j==0 else TEAL
            ax.bar(j,vj,width=.55,color=color,alpha=.91 if j else .56)
            ax.text(j,vj+1,str(vj),ha='center',va='bottom',color=color,fontsize=10.2,fontweight='bold')
            if k:ax.text(j,-5,str(j) if j<=0 else '+'+str(j),ha='center',va='top',fontsize=9.8,color=color)
    line(.185)
    text(.043,.135,'Matching',10.6,TEAL,True)
    text(.141,.135,'uses the two green cells in a block.',10.0,PALE)
    text(.465,.135,'Swapping',10.6,BLUE,True)
    text(.561,.135,'uses its two blue cells. A tie can hide offsetting changes.',10.0,PALE)
    text(.043,.076,'The image condition always uses the same eight slots from before departure. The cold condition starts without them.',9.9,PALE)
    text(.043,.031,'Both returns require physical actions. A reference route and annotated text boundaries are available only in this diagnostic.',9.4,PALE)
    for ext in ['pdf','png']:fig.savefig(DEST/('semantics.'+ext),dpi=220)
    fig.savefig(Y/'figures/semantics.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':main()
