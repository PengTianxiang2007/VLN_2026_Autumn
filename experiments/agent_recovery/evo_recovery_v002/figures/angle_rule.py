"""Action-only geometry and learning trace of a real single-branch development run."""
import csv
import math
import json
import sys
from contexts import X,Y,ROOT,DEST,plt,Line2D,INK,PALE,GRID,BLUE,TEAL,SIGNAL
from matplotlib.patches import FancyArrowPatch, Wedge
sys.path.insert(0,str(ROOT))
from core.evo_turnback.arc import GRID as ANGLES,threshold,stop_turn,bearing,experience,update

D='run_20261226_28_arc'
load=lambda f:json.loads(f.read_bytes())


def geometry(ax,row):
    f=row['whole']
    n=f.rindex('F')+1
    arrival=f[:n]
    turn=row['plan'][n:]
    assert len(turn)==6 and len(f)-n==10 and set(f[n:])=={'R'}
    assert stop_turn(f,90)==row['plan'] and abs(bearing(arrival)-180.)<.01
    assert abs(bearing(f)-30)<.001 and row['moves']=='26'
    dist=.25*arrival.count('F')
    ax.set_aspect('equal')
    ax.set_xlim(-1.95,3.33); ax.set_ylim(-.65,1.94)
    ax.axis('off')
    ax.add_patch(Wedge((0,0),1.18,90,180,facecolor='#e3f3ef',alpha=1))
    ax.add_patch(Wedge((0,0),1.18,30,90,facecolor='#f9eae2',alpha=1))
    ax.add_patch(Wedge((dist,0),.38,0,360,facecolor='#fbeee8',edgecolor='none'))
    for j in range(11):
        z=math.radians(bearing(f[:n+j]))
        c=TEAL if j<=6 else SIGNAL
        ax.plot([.94*math.cos(z),1.10*math.cos(z)],[.94*math.sin(z),1.10*math.sin(z)],lw=1.2,color=c)
    def vec(a,b,c,l=2,style='-'):
        ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=13.,color=c,lw=l,linestyle=style,shrinkA=0,shrinkB=0))
    vec((dist-.13,0),(.13,0),BLUE,1.8)
    vec((0,0),(-1.32,0),PALE,1.6)
    vec((0,0),(0,1.45),TEAL,2.7)
    vec((0,0),(1.48*math.cos(math.pi/6),.74),SIGNAL,1.7,'--')
    ax.scatter([0,dist],[0,0],s=[95,65],c=[INK,SIGNAL],ec='white',lw=1,zorder=9)
    T=lambda x,y,t,c,s=9,ha='center':ax.text(x,y,t,fontsize=s,color=c,fontweight='bold',ha=ha,va='center')
    T(-1.30,.31,'Arrival',PALE,9.25)
    T(0,1.72,'Hand back at 90°',TEAL,10.4)
    T(1.75,.96,'Full turn to 30°',SIGNAL,9.4)
    T(.0,-.32,'Return',INK,9.45)
    T(dist,-.48,'Alarm',SIGNAL,9.45)
    T(dist/2,-.18,'11 forward steps',BLUE,8.5)


def main():
    with (X/D/'paired.csv').open() as f:rows=list(csv.DictReader(f))
    r,=[v for v in rows if v['eid']=='875']
    assert (r['native'],r['live'],r['event'],r['returned'])==('1','0','away','1')
    banks=[load(Y/D/f'G{x}.json') for x in range(5)]
    for k in range(4):
        events=[]
        for row in rows:
            if row['block']!=str(k) or not int(row['physical']):continue
            d=load(Y/D/f"round{k}"/('episode-'+row['eid'])/'actions_only.json')
            events.append(experience(**d))
        assert update(banks[k],events)==banks[k+1]
    fig=plt.figure(figsize=(11.6,5.98),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def rule(y):fig.add_artist(Line2D([.041,.957],[y,y],transform=fig.transFigure,color=GRID,lw=.9))
    text(.041,.947,'EVORECOVERYNAV    /    ONE TRAJECTORY PER UPDATE EXAMPLE',8.7,TEAL,True)
    text(.041,.87,'What can an agent learn from walking back?',19.2,INK,True)
    text(.041,.816,'The controller learns a minimum viewing angle away from the alarm. It can omit final turns without changing where it returns.',10.15,PALE)
    rule(.776)
    text(.041,.716,'A   ·   Choose the last turn',11.8,INK,True)
    text(.537,.716,'B   ·   Count revisits from executed actions',11.8,INK,True)
    text(.041,.667,'Episode 875    /    block 4    /    90° minimum',9.85,PALE)
    text(.537,.667,'Net classification gains after 183 tasks',9.85,PALE)
    geometry(fig.add_axes([.043,.28,.45,.365]),r)
    ax=fig.add_axes([.565,.335,.386,.274])
    for y in [-12,-6,0,6]:ax.axhline(y,color=PALE if y==0 else GRID,lw=.9 if y==0 else .6)
    for j,(x,z) in enumerate(zip(ANGLES,[0]+banks[4])):
        c=TEAL if x==threshold(banks[4]) else (BLUE if z>=0 else SIGNAL)
        ax.bar(x,z,width=9.5,color=c,alpha=1 if x==45 else .82,zorder=2)
        if x in (45,90,180):ax.text(x,z+(1 if z>=0 else -2),f'{z:+d}',fontsize=9,ha='center',color=c,fontweight='bold')
    ax.set_ylim(-16.,9.1);ax.set_xlim(-7.,188.)
    ax.set_xticks([0,45,90,135,180],['0°','45°','90°','135°','180°'])
    ax.set_yticks([-12,-6,0,6])
    ax.tick_params(axis='both',length=0,pad=6,labelsize=9.15,colors=PALE)
    for spine in ax.spines.values():spine.set_visible(False)
    text(.041,.236,'The controller keeps 6 of 10 final turns.',10,TEAL,True)
    text(.041,.189,'No revisit in 32 actions. The expert still fails this task.',9.45,INK)
    text(.537,.236,'   →   '.join(f'{threshold(z)}°' for z in banks),11,TEAL,True)
    text(.537,.189,'The lower threshold wins the final tie between 45° and 90°.',9.29,INK)
    rule(.148)
    text(.041,.098,'For each candidate angle, add one for a revisit below that angle and subtract one for moving away. Unknown outcomes add nothing.',9.3,PALE)
    text(.041,.048,'Development only   /   46 physical interventions   /   13 revisits, 26 moving away, 7 unknown   /   103 successes vs. 106 without intervention',9.15,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('angle_rule.'+ext),dpi=212)
    fig.savefig(Y/'figures/angle_rule.png',dpi=100)
    plt.close(fig)


if __name__=='__main__':main()
