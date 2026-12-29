"""Two-way within-route effect. Keep individual slopes and direction controls visible."""
import json
from contexts import X,Y,DEST,plt,Line2D,INK,PALE,GRID,BLUE,TEAL,SIGNAL


def main():
    d=json.loads((X/'run_20261226_13_heading/summary.json').read_text())
    fig=plt.figure(figsize=(11.6,6.08),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def rule(y):fig.add_artist(Line2D([.041,.955],[y,y],transform=fig.transFigure,color=GRID,lw=.9))
    text(.041,.95,'EVORECOVERYNAV    /    SAME POSITION, EQUAL ACTION BUDGET',8.9,TEAL,True)
    text(.041,.875,'Turning the camera changes when history helps',19.3,INK,True)
    text(.041,.823,'Both views follow the same physical correction. Six turns restore the reference heading or turn the camera 90° sideways.',10.2,PALE)
    rule(.787)
    for j,(key,name) in enumerate([('new','Additional routes'),('open','OpenNav-100')]):
        s=d[key]
        n=s['n']
        assert n==41
        left=.073+.467*j
        text(left-.032,.733,name,11.7,INK,True)
        text(left+.37,.732,f'{n} tasks   /   {s["history_minus_original"]["scenes"]} buildings',9.7,PALE,False,'right')
        ax=fig.add_axes([left,.318,.381,.37])
        for h in range(0,41,10):ax.axhline(h,color=GRID,lw=.78,zorder=0)
        ax.set_xlim(-.21,1.18)
        ax.set_ylim(0,41)
        ax.set_xticks([0,1],['Aligned','90° to the side'])
        ax.set_yticks([0,10,20,30,40])
        ax.tick_params(axis='both',length=0,pad=7,labelsize=9.3,colors=PALE)
        for spine in ax.spines.values():spine.set_visible(False)
        for label,color,marker,ls in [('original',BLUE,'s','-'),('repeat',SIGNAL,'D','--'),('history',TEAL,'o','-')]:
            a,b=[s[v+'_'+label]['success'] for v in ('aligned','side')]
            ax.plot([0,1],[a,b],lw=2.5 if label=='history' else 1.8,color=color,marker=marker,linestyle=ls,
                    mew=.9,mec='white',markersize=7.6,solid_capstyle='round',zorder=4 if label=='history' else 3)
            for i,y in enumerate([a,b]):
                offset=0
                if not j and i==1:
                    offset={'history':0,'repeat':-1.7,'original':1.7}[label]
                if j and i==0:
                    offset={'history':1,'repeat':-1,'original':0}[label]
                ax.text(i+(.044 if i else -.044),y+offset,str(y),color=color,va='center',ha='left' if i else 'right',fontsize=10.8,fontweight='bold')
        diff=s['history_minus_original']
        a,b=[100*s[v+'_history_minus_original']['delta_sr'] for v in ('aligned','side')]
        text(left-.032,.219,'History effect',9.8,PALE,True)
        text(left+.115,.218,f'{a:+.1f} pp   →   {b:+.1f} pp',11,TEAL,True)
        text(left-.032,.171,'Paired interaction',9.8,PALE,True)
        text(left+.115,.171,f'{100*diff["delta_sr"]:+.1f} pp    ·    building p = {diff["p_scene"]:.4f}',9.8,INK,True)
    rule(.143)
    for x,label,c,m,ls in [(.045,'Real history',TEAL,'o','-'),(.232,'Cold start',BLUE,'s','-'),(.405,'Repeated current view',SIGNAL,'D','--')]:
        fig.add_artist(Line2D([x,x+.035],[.096,.096],transform=fig.transFigure,c=c,lw=2,ls=ls))
        fig.add_artist(Line2D([x+.0175],[.096],transform=fig.transFigure,c=c,marker=m,mec='white',mew=.8,ms=7.7))
        text(x+.046,.088,label,9.65,c,True)
    text(.951,.088,'Vertical axis shows successful tasks out of 41.',9.25,PALE,False,'right')
    text(.041,.032,'History effect = real history minus cold start. Full instruction and pre-turn frames are held fixed. All returns use reference information.',8.83,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('yaw.'+ext),dpi=212)
    fig.savefig(Y/'figures/yaw.png',dpi=100)
    plt.close(fig)


if __name__=='__main__':main()
