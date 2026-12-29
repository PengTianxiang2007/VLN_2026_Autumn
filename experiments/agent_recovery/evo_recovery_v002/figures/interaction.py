"""Render the preregistered 10b interaction and the two diagnostic components."""
import json
from contexts import X,Y,DEST,plt,Line2D,INK,PALE,GRID,BLUE,TEAL,SIGNAL


def main():
    d=json.loads((X/'run_20261226_10b_interaction/summary.json').read_text())['moving']
    assert d['n']==41
    fig=plt.figure(figsize=(11.4,6.1),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(x,u,y,v):
        fig.add_artist(Line2D([x,u],[y,v],transform=fig.transFigure,color=GRID,lw=.85))
    text(.044,.95,'EVORECOVERYNAV     /     PHYSICAL INTERVENTIONS',8.9,TEAL,True)
    text(.044,.885,'Heading changes the effect of visual history',19.1,INK,True)
    text(.044,.83,'The same 41 departures, full instruction and fresh expert session. Every returned pose still requires further travel.',10.6,PALE)
    line(.044,.956,.79,.79)
    text(.045,.735,'Successes out of 41',11,INK,True)
    text(.593,.735,'How much does history help?',11,INK,True)
    text(.593,.686,'Same pre-departure frames minus cold start',9.5,PALE)
    ax=fig.add_axes([.08,.322,.432,.329])
    cond=['off','heading','restored']
    for y in (0,10,20,30,40):
        ax.axhline(y,color=GRID,lw=.74)
    for j,(tag,c,m,offset) in enumerate([('original',BLUE,'o',-3.75),('prefix',TEAL,'o',-4.1),('repeat',SIGNAL,'D',2.8)]):
        data=[d[st+'_'+tag]['success'] for st in cond]
        ax.plot(range(3),data,marker=m,color=c,markersize=6,lw=2.2,ls='--' if j==2 else '-',zorder=3)
        for x,y in enumerate(data):
            xt,dy=x,offset
            if x==0:
                xt,dy=[(-.05,3.),(.135,-1.25),(-.09,-4.)][j]
            ax.text(xt,y+dy,str(y),ha='center',color=c,fontsize=10.2,fontweight='bold')
    ax.set_ylim(0,40); ax.set_xlim(-.19,2.2)
    ax.set_xticks(range(3),['Leave route','Turn in place','Walk back to route'])
    ax.set_yticks([0,10,20,30,40])
    ax.tick_params(axis='both',colors=PALE,length=0,pad=6,labelsize=9.15)
    for s in ax.spines.values():s.set_visible(False)
    text(.047,.68,'Cold start',9.35,BLUE,True)
    text(.174,.68,'8 earlier views',9.35,TEAL,True)
    text(.337,.68,'8 copies of current view',9.35,SIGNAL,True)
    line(.555,.555,.735,.25)
    for i,(st,lbl) in enumerate(zip(cond,('At the departure point','Turn to reference heading','Return with the same heading'))):
        y=.591-i*.07
        text(.593,y,lbl,10.15,INK)
        diff=d[st+'_prefix']['sr']-d[st+'_original']['sr']
        text(.943,y,f'{100*diff:+.1f} pp',11,TEAL if diff>0 else SIGNAL,True,'right')
    line(.593,.943,.412,.412)
    x=d['restored_minus_off_vs_original']
    text(.593,.344,'Return vs. departure',10.3,INK,True)
    text(.943,.344,f"{100*x['delta_sr']:+.1f} pp",14,TEAL,True,'right')
    text(.593,.282,f"Paired p = {x['p_episode']:.3f}     ·     Building-level p = {x['p_scene']:.3f}",9.6,PALE)
    line(.044,.956,.215,.215)
    text(.044,.15,'The turn uses the reference heading at the return point. Both interventions use privileged information.',9.55,INK,True)
    text(.044,.096,'Earlier views come from before departure and are held fixed. Copies use the current camera at each intervention.',9.3,PALE)
    text(.044,.047,'StreamVLN on OpenNav-100   /   41 nonterminal returns in 8 buildings   /   9 native successes   /   pp = percentage points',8.95,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('interaction.'+ext),dpi=210)
    fig.savefig(Y/'figures/interaction.png',dpi=104)
    plt.close(fig)


if __name__=='__main__':main()
