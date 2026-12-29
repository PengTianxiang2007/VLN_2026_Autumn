"""Counts and decisions for the 26-rule family, after the four one-arm training blocks."""
import csv
import json
from collections import Counter
from matplotlib.patches import Rectangle
from contexts import X,DEST,plt,TEAL,PALE,INK,GRID,Line2D


def main():
    folder,=X.glob('run_*_60_learn_boundary')
    data=json.loads((folder/'summary.json').read_bytes())
    with (folder/'paired.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==234==sum(q['n'] for q in data['trace'][1:])
    f=plt.figure(figsize=(10.6,4.65),facecolor='white')
    def txt(x,y,t,size=10,colour=INK,bold=False,ha='left'):
        f.text(x,y,t,ha=ha,va='center',fontsize=size,color=colour,
               weight='bold' if bold else 'normal')
    def line(y):f.add_artist(Line2D([.036,.964],[y,y],transform=f.transFigure,color=GRID,lw=.86))
    def box(x,y,w,h,c):
        f.add_artist(Rectangle((x,y-h/2),w,h,transform=f.transFigure,edgecolor='none',facecolor=c))
    txt(.036,.941,'HANDOFF TRAINING    /    ONE TERMINAL BIT PER ROUTE',9.0,TEAL,True)
    txt(.036,.845,'How the preferred input changes across releases',18.2,INK,True)
    txt(.036,.752,'Each cell shows the cumulative signed vote at that angle. Colour gives the decision under a single boundary.',10.7,PALE)
    x=.225
    step=(.964-x)/13
    txt(.036,.643,'Release',10.1,INK,True)
    txt(.170,.643,'Total',10.1,INK,True,'center')
    for j in range(13):
        txt(x+(j+.5)*step,.643,str(j*15)+'°',9.95,INK,True,'center')
    line(.604)
    seen=Counter()
    for k,q in enumerate(data['trace'][1:],1):
        seen.update(int(r['angle']) for r in rows if int(r['stage'])==k-1)
        y=.548-.096*(k-1)
        txt(.036,y,'G'+str(k),10.6,INK,True)
        txt(.170,y,str(sum(seen.values())),10.4,INK,False,'center')
        for j,(value,arm) in enumerate(zip(q['bank'],q['choices'])):
            is_h=arm=='history'
            box(x+j*step,y,step-.0025,.084,TEAL if is_h else '#E9EFF3')
            label=(f'{value:+d}' if value else '0') if seen[j*15] else '–'
            txt(x+(j+.48)*step,y,label,10.1,'white' if is_h else INK,True,'center')
    txt(.036,.167,'Trials',10.1,PALE,True)
    for j in range(13):
        txt(x+(j+.485)*step,.167,str(seen[j*15]),10.1,PALE,False,'center')
    line(.124)
    box(.036,.066,.019,.043,TEAL)
    txt(.062,.066,'Earlier frames',10.3)
    box(.252,.066,.019,.043,'#E9EFF3')
    txt(.278,.066,'Cold start',10.3)
    txt(.964,.066,'Horizontal axis shows net rotation after the last forward step.',10.15,PALE,False,'right')
    for ext in ('pdf','png'):f.savefig(DEST/('boundary.'+ext),dpi=180)
    plt.close(f)


if __name__=='__main__':main()
