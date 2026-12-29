"""Plot a concrete command stream against the released state. No episode scores."""
import argparse
import math
import sys
import json
from contexts import X,Y,ROOT,DEST,plt,Line2D,INK,PALE,GRID,BLUE,TEAL,SIGNAL
from matplotlib.patches import FancyArrowPatch,Arc,Wedge,Rectangle
sys.path.insert(0,str(ROOT))
from core.evo_turnback.arc import bearing,stop_turn,observed
from core.evo_turnback.choice import sector,prefer,WARM,COLD
from core.evo_handoff.stream import sample_before
from core.evo_handback import decide,load_state


def command():
    rows=json.loads((Y/'run_20261226_40_alignment/cases.json').read_bytes())
    item,=[v for v in rows if v['eid']=='498']
    s=stop_turn(item['correction'],90)
    t,b=item['t'],item['b']
    h=t+len(s)
    assert (t,b,h)==(32,4,73) and s.endswith('FFFL') and sector(s)==('straight',15)
    assert abs(bearing(s)-100.8481487)<1e-6 and bearing(s+'L')<90
    return t,b,h,s


def geometry(fig,s):
    path=[observed(s[:i],'') for i in range(len(s)+1)]
    # Left-handed action coordinates become a top view with positive x to the right.
    xx=[-r.x for r in path]
    yy=[r.z for r in path]
    x,y=xx[-1],yy[-1]
    ax=fig.add_axes([.037,.325,.316,.38])
    ax.set_aspect('equal')
    ax.set(xlim=(-.75,4.62),ylim=(-4.68,.65))
    ax.axis('off')
    ax.plot(xx,yy,c=BLUE,lw=2.5,zorder=2)
    def arrow(p,q,c,lw=1.6):
        ax.add_patch(FancyArrowPatch(p,q,arrowstyle='-|>',mutation_scale=11,lw=lw,color=c,zorder=4))
    def at(p,q,label,c=PALE,size=9.25,b=False,ha='left'):
        ax.text(p,q,label,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha,va='center')
    ax.scatter([0],[0],s=92,edgecolor='white',lw=1.2,c=SIGNAL,zorder=6)
    ax.scatter([x],[y],c=TEAL,s=97,edgecolor='white',lw=1.2,zorder=7)
    ax.plot([0,x],[0,y],color=SIGNAL,ls=(0,(3,3)),lw=1.15)
    at(.31,.065,'t = 32    Alarm',SIGNAL,10.2,True)
    arrow((0,-1.22),(0,-1.90),BLUE)
    at(1.16,-1.26,'Rewind',BLUE,9.8,True)
    at(1.16,-1.68,'41 actions')
    at(.48,-4.24,'h = 73    Handoff',TEAL,10.2,True)
    ang=math.degrees(math.atan2(-y,-x))
    assert abs(ang-15-bearing(s))<1e-6
    ax.add_patch(Wedge((x,y),.98,15,ang,fc='#f4ded1',ec='none',zorder=-2))
    ax.add_patch(Arc((x,y),1.96,1.96,theta1=15,theta2=ang,lw=1.2,color=SIGNAL))
    ax.add_patch(Wedge((x,y),1.46,0,15,fc='#c1e7db',ec='none',zorder=-1))
    arrow((x,y),(x+1.94,y),PALE,1.05)
    arrow((x,y),(x+1.99,y+1.99*math.tan(math.pi/12)),TEAL)
    at(2.48,-2.27,'α = 101°',SIGNAL,10,True)
    at(3.14,-2.77,'β = 15°',TEAL,10,True)


def main(preview):
    t,b,h,s=command()
    bank=load_state('zero' if preview else None)
    d=decide(bank,frame=h,correction=s)
    assert d.sector=='straight' and d.angle==15
    slots=sample_before(h)
    names={COLD:'Current',WARM:'History'}
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.65,6.25),facecolor='white')
    def text(x,y,v,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,v,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def line(y,x=.041,z=.957,c=GRID,lw=.95):
        fig.add_artist(Line2D([x,z],[y,y],transform=fig.transFigure,color=c,lw=lw))
    def vline(x,y,z):fig.add_artist(Line2D([x,x],[y,z],transform=fig.transFigure,color=GRID,lw=.85))
    text(.041,.948,'EVORECOVERYNAV     /     FROZEN EXPERT     +     EXTERNAL CONTROLLER',8.9,TEAL,True)
    text(.041,.886,'One correction, one choice of visual context',19.6,INK,True)
    text(.041,.836,'The controller reads the motion it just executed. The expert keeps the full instruction and starts a fresh action queue.',10.9,PALE)
    line(.801)
    text(.041,.744,'1    Return after an alarm',12.1,INK,True)
    text(.39,.744,'2    Look up the final turn in a table of eight counts',12.1,INK,True)
    vline(.361,.311,.77)
    geometry(fig,s)
    text(.041,.29,'Motion estimate from example 498',9.5,PALE)
    text(.39,.684,'The return rule tries to keep the alarm site at least 90° off axis (α).',10.5,PALE)
    text(.39,.638,'The input rule uses only net rotation since the last forward action (β).',10.5,PALE)
    x=[.397,.644,.774,.905]
    for j,k in enumerate(['Final rotation','Current','History','Decision']):
        text(x[j],.568,k,10,INK,True,'center' if j else 'left')
    line(.547,.39)
    for i,(key,label) in enumerate([('straight','β ≤ 45°'),('turned','β > 45°')]):
        cell=bank[key]
        y=.497-i*.065
        if key==d.sector:
            fig.add_artist(Rectangle((.39,y-.017),.567,.064,fc='#e9f5f0',ec='none',transform=fig.transFigure,zorder=-2))
        color=TEAL if key==d.sector else INK
        text(x[0],y,label,10.35,color,True)
        for j,a in enumerate([COLD,WARM]):
            u,n=cell[a]
            text(x[j+1],y,f'{u} / {n}',10.65,color,False,'center')
        text(x[3],y,names[prefer(cell)],10.45,color,True,'center')
    line(.404,.39)
    text(.39,.357,'Training successes / trials by input. A decision uses smoothed rates.',9.8,PALE)
    text(.39,.309,'Here the final left turn is 15°. The table chooses '+names[d.arm].lower()+'.',10.4,TEAL,True)
    line(.259)
    text(.041,.206,'3    Hand control back',11.65,INK,True)
    text(.041,.152,'Current sends the view at h. History also sends eight slots strictly before h.',10.15,INK)
    text(.041,.11,'Here they are '+', '.join(str(i) for i in slots)+'. The expert navigates to termination.',9.5,PALE)
    vline(.642,.094,.224)
    text(.666,.206,'During training only',11.65,INK,True)
    text(.666,.152,'Record one terminal result in the used cell.',10.05,INK)
    text(.666,.11,'Publish the table between blocks.',9.5,PALE)
    text(.041,.036,'G0  /  DESIGN PREVIEW ONLY' if preview else 'G4  /  Fixed before evaluation. This example uses logged commands to illustrate the decision and does not estimate success.',9.05,PALE)
    if not preview:
        for ext in ('pdf','png'):fig.savefig(DEST/('handoff_rule.'+ext),dpi=220)
    fig.savefig(Y/'figures/handoff_rule.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--preview',action='store_true')
    main(p.parse_args().preview)
