"""Competing events measured from release, without treating an exit as a final failure."""
import csv
from matplotlib.patches import Rectangle
from contexts import X,Y,DEST,plt,Line2D,INK,PALE,TEAL,SIGNAL,GRID

WAIT='#dce8eb'
LEAVE='#b35838'


def profile(records):
    assert len(records)==43 and len({q['eid'] for q in records})==43
    def through(k):
        stopped=sum(int(q['after'])<=k and q['success']=='1' and not q['left'] for q in records)
        left=sum(q['left']!='' and int(q['left'])<=k for q in records)
        unresolved=43-stopped-left
        assert not any(int(q['after'])<=k and not q['left'] and q['success']=='0' for q in records)
        assert 0<=unresolved<=43
        return stopped,unresolved,left
    return list(zip(*(through(k) for k in range(65))))


def main():
    src=X/'run_20261227_49_stopping/initial_arms.csv'
    with src.open() as f:
        rows=[r for r in csv.DictReader(f) if r['study']=='26' and r['near']=='1']
    fig=plt.figure(figsize=(11.6,6.25),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(y):
        fig.add_artist(Line2D([.042,.957],[y,y],transform=fig.transFigure,color=GRID,lw=.85))
    text(.042,.951,'EVORECOVERYNAV     /     STOPPING AT THE GOAL',9.1,TEAL,True)
    text(.042,.883,'What if the expert can already stop?',19.8,INK,True)
    text(.042,.834,'The same 43 returns ended within 3 metres of the goal. Both sessions started with the complete instruction.',10.6,PALE)
    for x,title,c in [(.042,'Stopped successfully before leaving',TEAL),(.401,'Still navigating inside the radius',WAIT),
                      (.715,'Left at least once',LEAVE)]:
        fig.add_artist(Rectangle((x,.768),.014,.022,transform=fig.transFigure,facecolor=c,edgecolor='none'))
        text(x+.021,.767,title,9.8,INK)
    line(.732)
    for j,(arm,label) in enumerate([('cold','Cold start'),('history','Eight earlier images')]):
        g=[r for r in rows if r['arm']==arm]
        stopped,waiting,left=profile(g)
        assert (stopped[16],stopped[-1],left[-1])==((0,1,40) if j==0 else (33,38,5))
        success=sum(int(v['success']) for v in g)
        x=.056+.482*j
        text(x,.666,label,12.4,INK,True)
        text(x+.4,.667,f'{success}/43 final successes',10.5,TEAL if j else LEAVE,True,'right')
        ax=fig.add_axes([x,.313,.4,.314])
        ax.stackplot(range(65),stopped,waiting,left,colors=[TEAL,WAIT,LEAVE],step='post',lw=0)
        ax.set_ylim(0,43)
        ax.set_xlim(0,64)
        ax.set_yticks([0,10,20,30,43])
        ax.set_xticks([0,8,16,24,32,40,48,56,64])
        ax.tick_params(axis='both',labelsize=8.35,colors=PALE,length=0,pad=5)
        for s in ax.spines.values():s.set_visible(False)
        ax.axvline(16,ls=(0,(3,3)),lw=1.1,color=INK,alpha=.62)
        ax.set_xlabel('Expert actions after handoff',fontsize=9.4,color=PALE,labelpad=6)
        ax.text(17.5 if j else 8,24 if j else 22,'33 stopped by step 16' if j else '0 stopped\nby step 16',
                ha='left' if j else 'center',fontsize=9.7,fontweight='bold',
                 color='white' if j else INK,va='center')
        if j==0:ax.text(62,31,'40 had left',ha='right',fontsize=9.5,weight='bold',color='white')
        else:ax.text(62,11,'38 had stopped',ha='right',fontsize=9.5,weight='bold',color='white')
    line(.194)
    text(.042,.144,'After the first exit',10.1,INK,True)
    text(.042,.097,'Over the full budget, 41 cold starts left the radius. Two came back and succeeded. One more stopped before leaving,',10.,PALE)
    text(.042,.060,'and one stayed inside until timeout. With earlier images, all 38 successes occurred before the first exit.',10.,PALE)
    text(.042,.018,'A trajectory stays in the exit count even if it later succeeds. Counts on the vertical axis use the full denominator of 43.',8.9,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('stopping.'+ext),dpi=220)
    fig.savefig(Y/'figures/stopping.png',dpi=100)
    plt.close(fig)


if __name__=='__main__':main()
