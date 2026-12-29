"""Compare the two actual first interruptions with a shared cold restart."""
import csv
from statistics import median
from matplotlib.patches import Rectangle
from contexts import X,Y,DEST,plt,Line2D,INK,PALE,TEAL,SIGNAL,GRID,BLUE


def main():
    with (X/'analysis/detector_pairs.csv').open() as f:
        all_rows=list(csv.DictReader(f))
    assert len(all_rows)==297 and all(r['matches']=='1' for r in all_rows)
    def delta(r):return int(r['mia_t'])-int(r['moon_t'])
    common=sorted((r for r in all_rows if r['who']=='MI'),key=lambda r:(delta(r),r['scene'],int(r['eid'])))
    assert len(common)==53 and median(map(delta,common))==-20
    fig=plt.figure(figsize=(12.4,5.3),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left',v='baseline'):
        fig.text(x,y,s,fontsize=size,weight='bold' if b else 'normal',color=c,ha=ha,va=v)
    def line(x,y,x2,y2,c=GRID,lw=.8):
        fig.add_artist(Line2D([x,x2],[y,y2],transform=fig.transFigure,color=c,lw=lw))
    text(.038,.944,'EVORECOVERYNAV     /     FIRST INTERRUPTION',9.1,TEAL,True)
    text(.038,.86,'Earlier alarms reach a different set of tasks',18.3,INK,True)
    text(.038,.799,'Every comparison starts from the same native trajectory. Each alarm triggers a fresh session with the full instruction and no external motion.',10.15,PALE)
    line(.039,.746,.96,.746)
    text(.038,.667,'A     Which tasks trigger a restart?',11.7,INK,True)
    text(.038,.602,'Success counts   /   297 paired tasks',9.8,PALE)
    x=[.038,.205,.287,.379,.453]
    for i,s in enumerate(['First alarm','Tasks','Native','MOON','MIA']):
        text(x[i],.504,s,10,PALE,True,'right' if i else 'left')
    line(.038,.476,.454,.476)
    for j,(a,na) in enumerate([('MI','Both'),('M','MOON only'),('I','MIA only'),('neither','Neither'),('','All')]):
        rr=[r for r in all_rows if not a or r['who']==a]
        n,mo,mi=(sum(int(r[k]) for r in rr) for k in ('moon_native','moon','mia'))
        for i,v in enumerate([na,len(rr),n,mo,mi]):
            c=INK if i<3 or v==n else (TEAL if v>n else SIGNAL)
            text(x[i],.413-.071*j,str(v),10.9,c,not a or c!=INK,'right' if i else 'left')
        if j==3:line(.038,.173,.454,.173)
    line(.487,.116,.487,.688)
    text(.521,.667,'B     When both monitors fire',11.7,INK,True)
    text(.521,.602,'MIA step minus MOON step   /   53 tasks sorted by delay',9.8,PALE)
    ax=fig.add_axes([.567,.18,.387,.332],facecolor='white')
    xs=list(range(len(common)))
    ys=[delta(r) for r in common]
    yc=['#8da3ac' if r['moon']==r['mia'] else TEAL if r['mia']=='1' else SIGNAL for r in common]
    ax.bar(xs,ys,width=.78,color=yc,edgecolor='none',zorder=3)
    ax.set_ylim(-135,36)
    ax.set_xlim(-1,len(xs))
    ax.set_yticks([-120,-80,-40,0,20])
    ax.set_yticklabels(['−120','−80','−40','0','+20'],fontsize=9.2,color=PALE)
    ax.set_xticks([])
    ax.tick_params(axis='both',length=0,pad=5)
    for sp in ax.spines.values():sp.set_visible(False)
    ax.grid(axis='y',color=GRID,linewidth=.6)
    ax.axhline(0,color=INK,lw=.7)
    ax.text(34.2,-84,'Median  −20 steps',ha='center',weight='bold',color=INK,fontsize=10.6)
    ax.text(34.2,-110,'MIA fires first on 39 of 53',ha='center',color=PALE,fontsize=9.5)
    assert sum(y<0 for y in ys)==39
    for left,c,txt in [(.521,TEAL,'MIA wins 14'),(.677,SIGNAL,'MOON wins 9'),(.838,'#8da3ac','30 ties')]:
        fig.add_artist(Rectangle((left,.134),.009,.022,transform=fig.transFigure,fc=c,lw=0))
        text(left+.015,.136,txt,9.6,INK)
    line(.038,.09,.961,.09)
    text(.038,.034,'The MIA restart gains seven successes when both monitors fire and loses seven when only MIA fires. A silent monitor leaves the original expert in control.',9.25,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('alarms.'+ext),dpi=220)
    fig.savefig(Y/'figures/alarms.png',dpi=100)
    plt.close(fig)


if __name__=='__main__':main()
