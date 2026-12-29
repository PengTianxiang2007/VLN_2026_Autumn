"""Plot the registered orientation interactions, with their separate denominators."""
import json
from contexts import X,Y,DEST,plt,Line2D,INK,PALE,GRID,BLUE,TEAL,SIGNAL


def main():
    a,b=[json_load(p) for p in ['13_heading','41_asena_heading']]
    fig=plt.figure(figsize=(11.6,6.32),facecolor='white')
    def text(x,y,txt,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,txt,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def rule(y):
        fig.add_artist(Line2D([.041,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.86,zorder=-10))
    text(.041,.954,'EVORECOVERYNAV    /    TWO FROZEN NAVIGATION EXPERTS',9,TEAL,True)
    text(.041,.884,'How much of the reversal survives repeated images?',18.8,INK,True)
    text(.041,.834,'Each point is an input effect when aligned minus the same effect when facing sideways. A positive value favors aligned use.',10.2,PALE)
    rule(.804)
    text(.041,.759,'Handoff contrast',9.5,PALE,True)
    text(.551,.759,'Interaction (percentage points)',9.5,PALE,True,'center')
    text(.839,.759,'Estimate [95% CI]',9.4,PALE,True,'center')
    text(.958,.759,'p',10,PALE,True,'right')
    anchor=.688
    step=.057
    ax=fig.add_axes([.365,anchor-9*step,.36,10*step],facecolor='none')
    for k in [-30,0,30,60,90]:
        ax.axvline(k,c=GRID if k else PALE,lw=1.05 if not k else 1.22,ls=':' if k else '-',zorder=0)
    ax.set_ylim(9,-1)
    ax.set_xlim(-41,115)
    ax.set_xticks([-30,0,30,60,90])
    ax.set_yticks([])
    ax.tick_params(axis='x',length=0,pad=6,labelsize=8.8,colors=PALE)
    for s in ax.spines.values():s.set_visible(False)
    sets=[(a['new'],'StreamVLN','Additional · 41'),(a['open'],'StreamVLN','OpenNav · 41'),(b,'ASENA-VLN','OpenNav · 22')]
    groups=[('history_minus_original','History − cold',TEAL),('repeat_minus_original','Repeat − cold',BLUE),('history_minus_repeat','History − repeat',SIGNAL)]
    for i,(sample,exp,group) in enumerate(sets):
        d=sample[groups[0][0]]
        assert abs(d['delta_sr']-sum(sample[k]['delta_sr'] for k,_,_ in groups[1:]))<1e-7
        y0=anchor-3.11*i*step
        text(.041,y0-.046,exp,10.35,INK,True)
        text(.041,y0-.078,group,9.0,PALE)
        if i:rule(y0+.033)
        for j,(k,label,c) in enumerate(groups):
            rec=sample[k]
            y=3.11*i+j*.90
            row=anchor-y*step-.007
            m=rec['delta_sr']*100
            l,h=[x*100 for x in rec['scene_bootstrap95']]
            ax.plot([l,h],[y,y],lw=1.9,color=c,solid_capstyle='round',zorder=2)
            ax.plot(m,y,marker=['o','s','D'][j],ms=7.7,mec='white',mew=1.0,color=c,zorder=3)
            text(.188,row,label,9.7,c,j==0)
            text(.839,row,f'{m:+.1f}  [{l:.1f}, {h:.1f}]'.replace('-','−'),9.5,INK,j==0,'center')
            text(.958,row,f"{rec['p_scene']:.3f}",9.5,INK,j==0,'right')
    rule(.114)
    text(.041,.071,'Intervals resample buildings. Two-sided tests flip all paired differences within each building. With seven or eight buildings the two can disagree.',8.9,PALE)
    text(.041,.028,'History − cold is the sum of the two other contrasts. An interaction can exceed 100 points. The groups share buildings.',8.9,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('experts.'+ext),dpi=212)
    fig.savefig(Y/'figures/experts.png',dpi=100)
    plt.close(fig)


def json_load(name):
    return json.loads((X/('run_20261226_'+name)/'summary.json').read_text())


if __name__=='__main__':main()
