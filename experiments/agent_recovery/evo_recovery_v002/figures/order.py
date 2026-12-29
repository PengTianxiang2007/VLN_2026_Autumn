"""First-step action distributions in the mirrored sequence probe."""
import json
from matplotlib.patches import Rectangle
from contexts import X,DEST,plt,TEAL,BLUE,PALE,INK,GRID,SIGNAL,Line2D

COLOURS={'left':BLUE,'right':SIGNAL,'forward':TEAL,'stop':'#BECBD1'}
WORDS={'left':'Left','right':'Right','forward':'Forward','stop':'Stop'}


def main():
    folder,=X.glob('run_*_61_progress_probe')
    info=json.loads((folder/'summary.json').read_bytes())
    n=info['sites']
    assert n==51 and info['calls']==10*n
    f=plt.figure(figsize=(10.8,5.0),facecolor='white')
    def text(x,y,t,size=10,colour=INK,bold=False,ha='left'):
        f.text(x,y,t,ha=ha,va='center',fontsize=size,color=colour,weight='bold' if bold else 'normal')
    def line(y,c=GRID):f.add_artist(Line2D([.035,.965],[y,y],transform=f.transFigure,color=c,lw=.85))
    def box(x,y,w,h,c):
        f.add_artist(Rectangle((x,y-h/2),w,h,transform=f.transFigure,edgecolor='none',facecolor=c))
    text(.035,.937,'INSTRUCTION ORDER   /   FIRST ACTION AT 51 LOCATIONS',9.0,TEAL,True)
    text(.035,.853,'Which step is still due after a full turn?',18.0,INK,True)
    text(.035,.771,'The current view is identical. The same eight images from the latest circle appear in one of two orders.',10.7,PALE)
    for i,(act,c) in enumerate(COLOURS.items()):
        x=.035+.118*i
        box(x,.687,.016,.031,c)
        text(x+.022,.687,WORDS[act],10.2)
    text(.964,.687,'Numbers inside the bars count the most frequent actions.',9.7,PALE,False,'right')
    for x,t in zip([.035,.234,.336,.455,.72],['Itinerary','Last turn','Next step','Full instruction','Correct suffix']):
        text(x,.583,t,10.15,INK,True)
    line(.539)
    for i,(key,itinerary,turn) in enumerate([('LR1','Left, right, forward','Left'),('LR2','Left, right, forward','Right'),
                          ('RL1','Right, left, forward','Right'),('RL2','Right, left, forward','Left')]):
        y=.474-i*.093
        target=info['full']['cells'][key]['target']
        text(.035,y,itinerary,10.1)
        text(.234,y,turn,10.1)
        text(.336,y,WORDS[target],10.1,COLOURS[target],True)
        for kind,x in [('full',.455),('suffix',.72)]:
            q=info[kind]['cells'][key]
            assert q['target']==target and sum(q['counts'].values())==n
            for act,c in COLOURS.items():
                value=q['counts'].get(act,0)
                width=.239*value/n
                if value:
                    box(x,y,width,.062,c)
                    if value>=6:text(x+width/2,y,str(value),9.6,'white' if act!='stop' else INK,True,'center')
                x+=width
    line(.334,'#E3ECEE')
    line(.13)
    text(.035,.064,'Four correct choices at the same location',10.1,INK,True)
    for a,x in [('full',.455),('suffix',.72)]:
        text(x,.064,f"{info[a]['all_correct']} of {n}",10.75,TEAL,True)
    for ext in ('pdf','png'):f.savefig(DEST/('order.'+ext),dpi=180)
    plt.close(f)


if __name__=='__main__':main()
