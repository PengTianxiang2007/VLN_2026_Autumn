"""Action data only. Histograms and immutable margins for #35."""
from contexts import X,Y,DEST,INK,PALE,GRID,TEAL,BLUE,SIGNAL,plt,Line2D
import csv


def rows(name):
    with (X/'analysis'/('support_'+name+'.csv')).open() as f:
        return [r for r in csv.DictReader(f) if r['study']=='35']


def main():
    bins=[0]*12,[0]*12
    signals=rows('actions')
    for r in signals:
        if int(r['labelled']):
            bins[r['batch']!='1'][min(11,int((float(r['angle'])+1e-9)//15))]+=1
    by_batch=[[int(s['after']) for s in sorted(rows('scores'),key=lambda x:int(x['threshold'])) if s['batch']==b]
        for b in '1234']
    assert len(signals)==175 and sum(bins[0])==40 and sum(bins[1])==102
    assert [sum(u[:4]) for u in bins]==[30,0]
    assert all(a[:5]==[0,10,16,16,20] and max(a)==20 for a in by_batch)
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.4,5.72),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.95))
    text(.043,.951,'EVORECOVERYNAV     /     FEEDBACK FROM EXECUTED ACTIONS',8.8,TEAL,True)
    text(.043,.878,'Why the learned threshold stopped moving',19.4,INK,True)
    text(.043,.822,'The first block selected 60°. In the next three blocks, every usable observation came from a larger or equal angle.',10.95,PALE)
    line(.783)
    text(.043,.722,'A    Which angles did the agent try?',12.,INK,True)
    text(.528,.722,'B    Which scores could still change?',12.,INK,True)
    text(.043,.671,'Block 1    /    40 labels',9.6,BLUE,True)
    text(.244,.671,'Blocks 2–4    /    102 labels',9.6,TEAL,True)
    text(.528,.671,'Margins after each training block',9.6,PALE)
    for j in range(2):
        ax=fig.add_axes([.078+.484*j,.285,.385,.33])
        ax.set_xlim(-3,182 if not j else 198)
        ax.set_ylim((-1,81) if not j else (-36,26))
        ax.set_xticks(range(0,181,30),labels=[str(i)+'°' for i in range(0,181,30)])
        ax.set_yticks([0,20,40,60,80] if not j else [-30,-15,0,15])
        ax.tick_params(length=0,labelsize=9.2,colors=PALE,pad=4)
        for s in ax.spines.values():s.set_visible(False)
        ax.grid(axis='y',c=GRID,lw=.67)
        ax.set_axisbelow(True)
        ax.axvspan(0,60,fc='#f9efe7',zorder=-1)
        ax.axvline(60,c=SIGNAL,lw=1.2,ls=(0,(3,2)),zorder=1)
        ax.set_xlabel(('Angle at handoff' if not j else 'Candidate threshold')+'  (degrees)',color=PALE,size=9.6,labelpad=7)
        if not j:
            for i,c in enumerate([BLUE,TEAL]):
                ax.bar([15*b+4.4+i*6.15 for b in range(12)],bins[i],width=5.8,color=c,zorder=2)
            ax.text(30,53,'30 / 40',ha='center',color=BLUE,fontsize=11.5,fontweight='bold')
            ax.text(30,40,'0 / 102',ha='center',color=TEAL,fontsize=11.5,fontweight='bold')
            ax.text(30,30,'below 60°',ha='center',color=SIGNAL,fontsize=9.1)
            ax.text(78,74,str(bins[1][4]),ha='left',color=TEAL,fontsize=10,fontweight='bold')
            ax.text(95,56,'Counts by 15° interval',color=PALE,fontsize=9.4)
        else:
            ax.axhline(0,c=PALE,lw=.7)
            for k,c in zip(range(4),[BLUE,'#7a99b9','#619d96',TEAL]):
                v=by_batch[k]
                ax.plot(list(range(0,181,15)),v,color=c,lw=1.65,marker='o',ms=4.75,markeredgewidth=.45,
                        markeredgecolor='white',zorder=3)
                ax.text(185,v[-1],'G'+str(k+1),ha='left',va='center',color=c,fontsize=9.5,fontweight='bold')
            ax.text(29,-11,'Same scores',ha='center',color=SIGNAL,fontsize=9.5,fontweight='bold')
            ax.text(29,-20,'in all 4 blocks',ha='center',color=SIGNAL,fontsize=9.2)
            ax.annotate('Winner',xy=(60,20),xytext=(89,21),ha='left',va='center',color=INK,fontsize=9.7,
                        arrowprops={'arrowstyle':'->','color':INK,'lw':.85})
    line(.174)
    text(.043,.123,'What the update can learn',10.5,INK,True)
    text(.043,.077,'Only thresholds above the observed angle receive a vote. The later labels could favor stricter cutoffs, but could never lower 60°.',9.95,PALE)
    text(.043,.032,'1,536 training routes  /  202 alarms  /  175 physical interventions  /  142 usable action labels. Final success plays no role in these votes.',9.2,PALE)
    DEST.mkdir(exist_ok=True)
    (Y/'figures').mkdir(exist_ok=True)
    for ext in ('pdf','png'):fig.savefig(DEST/('support.'+ext),dpi=220)
    fig.savefig(Y/'figures/support.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':main()
