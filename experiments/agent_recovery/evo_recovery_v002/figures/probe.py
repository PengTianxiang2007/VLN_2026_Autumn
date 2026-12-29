"""First-step bias under the same pixels at the same pose, six prompt conditions."""
import json
from contexts import X,Y,DEST,plt,Line2D,INK,PALE,GRID,BLUE,TEAL,SIGNAL


def main():
    d=json.loads((X/'run_20261226_32b_prompt/summary.json').read_text())
    assert d['plans']==984 and d['overall']['initial_mismatch']==0
    exp=d['new']
    fig=plt.figure(figsize=(11.6,6.04),facecolor='white')
    def label(x,y,txt,size=10,c=INK,b=0,ha='left'):
        fig.text(x,y,txt,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(y):
        fig.add_artist(Line2D([.041,.955],[y,y],transform=fig.transFigure,color=GRID,lw=.9))
    label(.041,.949,'EVORECOVERYNAV    /    THE FIRST ACTION AFTER HANDOFF',8.8,TEAL,1)
    label(.041,.874,'Repeating the current view already favors forward motion',18.5,INK,1)
    label(.041,.818,'41 routes across eight buildings. At each return, the current view and instruction are held fixed within an orientation.',10.2,PALE)
    line(.782)
    for j,(state,name) in enumerate([('aligned','Aligned'),('side','90° to the side')]):
        data=exp['observations'][state]
        ax=fig.add_axes([.155+j*.423,.385,.322,.27])
        for x in (0,.25,.5,.75,1.):
            ax.axvline(x,c=GRID,lw=.67,zorder=0)
        ax.set(xlim=(-.01,1.01),ylim=(-.42,2.42))
        ax.set_xticks([0,.25,.5,.75,1],['0','25','50','75','100%'])
        ax.set_yticks([0,1,2],[] if j else ['Real history','Repeated view','No slots'])
        ax.tick_params(axis='both',length=0,pad=8,labelsize=9.5,colors=PALE)
        for s in ax.spines.values():s.set_visible(False)
        for level,mode in enumerate(['real','repeat','empty']):
            for prompt,offset,color in [(1,.128,TEAL),(0,-.128,BLUE)]:
                rec=data[mode+str(prompt)]
                value=rec['prob']
                ax.barh(level+offset,value,.18,color=color,zorder=2)
                ax.text(value+.016,level+offset,f'{value:.1%}',va='center',size=8.8,color=color,fontweight='bold')
        label(.154+j*.423,.705,name,11.5,INK,1)
    for i,(t,c) in enumerate([('With history cue',TEAL),('No history cue',BLUE)]):
        x=.266+i*.159
        fig.add_artist(Line2D([x,x+.023],[.714,.714],lw=5,color=c,transform=fig.transFigure))
        label(x+.033,.707,t,9.1,c,1)
    line(.289)
    for j,(k,n) in enumerate([('repeat1-empty1','Repeated view − no slots'),('real1-repeat1','Real history − repeated view'),('repeat1-repeat0','Cue effect with repeated views')]):
        stat=exp['paired'][k]['p']
        x=.041+j*.313
        label(x,.231,n,10,INK,1)
        label(x,.164,f"{100*stat['mean']:+.1f} pp",15,TEAL if not j else INK,1)
        label(x+.117,.167,f"adj. p = {stat['holm']:.4f}",9.3,PALE)
    label(.041,.090,'Bars give the mean probability of forward among four action codes. Contrasts give equal weight to both orientations for each route.',9.0,PALE)
    label(.041,.043,'The first two contrasts keep the cue. Adding slots also changes the input length and visual tokens. Tests flip buildings and use Holm correction.',8.9,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('probe.'+ext),dpi=212)
    fig.savefig(Y/'figures/probe.png',dpi=100)
    plt.close(fig)


if __name__=='__main__':main()
