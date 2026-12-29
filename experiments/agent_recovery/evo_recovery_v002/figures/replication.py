"""The same eight observations before a turn, after the turn and after re-entry."""
from contexts import X,Y,DEST,INK,PALE,GRID,TEAL,BLUE,SIGNAL,plt,Line2D
import json

def main():
    ref=json.loads((X/'analysis/components.json').read_bytes())['37']
    q=ref['cells']
    b=ref['effects']
    assert {v['n'] for v in q.values()}=={63}
    assert [q[z+'H']['success'] for z in 'tuh']==[7,35,41]
    assert [(b[z+'_HC']['net'],b[z+'_RC']['net'],b[z+'_HR']['net']) for z in 'uh']==[(34,21,13),(43,32,11)]
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.45,5.9),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,c=GRID,lw=.85))
    text(.043,.95,'EVORECOVERYNAV     /     63 NONTERMINAL RETURNS     /     11 BUILDINGS',8.8,TEAL,True)
    text(.043,.88,'A turn changes the value of the same visual history',19.1,INK,True)
    text(.043,.826,'StreamVLN starts a fresh session. The eight historical slots come from before the first departure in all three conditions.',10.75,PALE)
    line(.792)
    text(.043,.732,'A    Successes out of 63',12.1,INK,True)
    text(.506,.732,'B    Change in the history effect',12.1,INK,True)
    for x,k,c in [(.043,'Earlier images',TEAL),(.207,'Cold start',BLUE),(.33,'Repeated view',SIGNAL)]:
        text(x,.68,k,9.7,c,True)
    text(.506,.68,'Paired change from departure, percentage points',9.75,PALE)
    ax=fig.add_axes([.074,.292,.368,.343])
    ax.set_xlim(-.26,2.28);ax.set_ylim(0,48)
    ax.set_xticks([0,1,2],labels=['Departure','Turn only','Return'])
    ax.set_yticks([0,10,20,30,40])
    ax.grid(axis='y',color=GRID,lw=.72)
    ax.tick_params(length=0,labelsize=9.5,colors=PALE,pad=6)
    for s in ax.spines.values():s.set_visible(False)
    for arm,color,marker,labels in [('C',BLUE,'s',[3.8,-4.9,-4.7]),('R',SIGNAL,'D',[4.2,.6,-4.35]),
                                   ('H',TEAL,'o',[-4.0,4.2,4.0])]:
        v=[q[z+arm]['success'] for z in 'tuh']
        ax.plot([0,1,2],v,color=color,marker=marker,ms=7,lw=2.25,markeredgecolor='white',markeredgewidth=.85)
        for i,y in enumerate(v):
            x=i+.145 if (arm=='R' and i==1) else i
            ax.text(x,y+labels[i],str(y),color=color,weight='bold',ha='center',va='center',fontsize=10.1,
                    bbox=dict(facecolor='white',edgecolor='none',pad=.5,alpha=.84))
    text(.252,.204,'Earlier minus cold changes from −23 to +11 to +20.',9.7,INK,True,'center')
    ax=fig.add_axes([.684,.27,.262,.369])
    ax.set(xlim=(-20,102),ylim=(0,7))
    ax.set_xticks([-20,0,20,40,60,80,100])
    ax.set_yticks([])
    ax.tick_params(length=0,labelsize=8.8,colors=PALE,pad=5)
    for s in ax.spines.values():s.set_visible(False)
    ax.grid(axis='x',lw=.64,color=GRID)
    ax.axvline(0,c=INK,lw=1,alpha=.88)
    ax.axhline(3.5,c=GRID,lw=.75)
    for group,st in enumerate('uh'):
        at=6.45-group*3.58
        text(.506,.27+.369*at/7-.008,'Turn only' if st=='u' else 'Physical return',9.85,INK,True)
        for idx,(code,name,c) in enumerate([('HC','Earlier − cold',TEAL),('RC','Repeat − cold',SIGNAL),
                                            ('HR','Earlier − repeat',BLUE)]):
            yy=at-.79-idx*.83
            v=b[st+'_'+code]
            x=v['delta_sr']*100
            low,high=[100*a for a in v['scene_bootstrap95']]
            text(.514,.27+.369*yy/7-.008,name,9.25,c,idx==0)
            ax.plot([low,high],[yy,yy],c=c,lw=2.0,solid_capstyle='round')
            ax.scatter(x,yy,c=c,marker='o' if idx==0 else 's',zorder=3,s=36,ec='white',lw=.75)
            ax.text(high+2.7,yy,'%+.1f'%x,ha='left',va='center',color=c,weight='bold',size=9.35)
    line(.165)
    text(.043,.115,'The turn holds position fixed and matches the final heading of the full correction. Each task supplies all nine observations.',10.05,INK)
    text(.043,.071,'Whiskers use 10,000 building resamples. The two primary contrasts compare earlier images with cold start. Both adjusted p values are 0.0039.',9.3,PALE)
    text(.043,.03,'Repeat uses the current image in all eight slots. The two secondary changes add to the first one in each group.',9.3,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('replication.'+ext),dpi=220)
    fig.savefig(Y/'figures/replication.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':main()
