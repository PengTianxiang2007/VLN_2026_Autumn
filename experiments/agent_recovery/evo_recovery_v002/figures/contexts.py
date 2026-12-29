"""A single figure covering the two paired controls and both experts."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

X=Path(__file__).resolve().parents[1]
ROOT=X.parents[2]
Y=ROOT/'outputs'/X.relative_to(ROOT/'experiments')
DEST=ROOT.parents[2]/'EvoRecoveryNav/figures'
INK='#152c3a'
PALE='#526c78'
GRID='#d4e0e3'
BLUE='#3565a3'
TEAL='#087969'
SIGNAL='#b35630'


def main():
    raw=json.loads((X/'controlled/summary.json').read_text())
    fig=plt.figure(figsize=(11.4,6.1),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.8))
    text(.043,.955,'EVORECOVERYNAV     /     CONTROLLED HANDOFFS',8.8,TEAL,True)
    text(.043,.89,'Does the expert need the actual history?',19.5,INK,True)
    text(.043,.838,'At the same returned pose, the full instruction stays fixed. Only the visual context changes.',11,PALE)
    text(.043,.763,'Expert and distance to goal',10,INK,True)
    for x,t in ((.314,'Cold'),(.394,'Real'),(.474,'Repeat')):
        text(x,.763,t,10,INK,True,'center')
    text(.743,.763,'Success difference, percentage points',10,INK,True,'center')
    line(.735)
    ax=fig.add_axes([.556,.213,.39,.51])
    ax.set(xlim=(-47,102),ylim=(0,4))
    for x in [-40,-20,0,20,40,60,80,100]:
        ax.axvline(x,c=PALE if x==0 else GRID,lw=1.1 if x==0 else .55,zorder=0)
    ax.set_xticks([-40,-20,0,20,40,60,80,100])
    ax.tick_params(axis='x',colors=PALE,labelsize=8,length=0,pad=5)
    ax.set_yticks([])
    for s in ax.spines.values():s.set_visible(False)
    for j,(k,g) in enumerate([('streamvln','moving'),('asenavln','moving'),('streamvln','near'),('asenavln','near')]):
        v=raw[k][g];n=v['native']['n'];y=3.5-j;cy=.213+.51*y/4
        label='StreamVLN' if k=='streamvln' else 'ASENA-VLN'
        tag='Needs further travel   ·   ≥ 3 m' if g=='moving' else 'Inside goal region   ·   < 3 m'
        text(.043,cy+.008,label,11.5,INK,True)
        text(.043,cy-.025,tag,9,PALE)
        for x,a in ((.314,'original'),(.394,'history'),(.474,'repeat')):
            text(x,cy+.006,str(v[a]['success'])+'/'+str(n),11,INK,True,'center')
            text(x,cy-.026,'%.1f%%'%(v[a]['sr']*100),9,PALE,False,'center')
        for idx,(a,color,m) in enumerate([('original',BLUE,'o'),('repeat',TEAL,'s')]):
            metric=v['history_vs_'+a]
            lo,hi=[x*100 for x in metric['scene_bootstrap95']]
            d=metric['delta_sr']*100
            h=y+.173-idx*.33
            ax.plot([lo,hi],[h,h],lw=2.1,c=color,solid_capstyle='round',zorder=2)
            ax.scatter(d,h,s=39,marker=m,ec='white',lw=.95,fc=color,zorder=3)
            outside=hi>82
            ax.text(lo-4.7 if outside else hi+4.7,h,('%+.1f'%d),va='center',
                    ha='right' if outside else 'left',fontsize=9.5,fontweight='bold',color=color)
    line(.468)
    text(.043,.156,'Real minus cold',9.7,BLUE,True)
    text(.231,.156,'Real minus repeated current view',9.7,TEAL,True)
    line(.131)
    text(.043,.087,'Intervals resample scenes 10,000 times. Each expert is evaluated on its own first departures. Near-goal episodes are shown separately.',8.85,PALE)
    text(.043,.043,'Physical return uses a reference-route controller and aligned heading. These trials diagnose handoff behavior and cannot estimate online performance.',8.65,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('contexts.'+ext),dpi=210)
    fig.savefig(Y/'figures/contexts.png',dpi=105)
    plt.close(fig)


if __name__=='__main__':main()
