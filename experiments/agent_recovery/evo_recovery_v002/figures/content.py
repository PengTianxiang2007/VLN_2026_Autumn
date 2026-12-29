"""The same switch with and without earlier images."""
import json,math
from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,Line2D

LABELS={
   '43/replica':'StreamVLN, 0° and 90°',
   '53/middle':'StreamVLN, 30° and 60°',
   '54/ends':'ASENA-VLN, 0° and 90°',
   '54/middle':'ASENA-VLN, 30° and 60°',
   '52/r2r':'StreamVLN, R2R',
   '52/rxr':'StreamVLN, RxR',
   '55/r2r':'R2R',
   '55/open':'OpenNav',
   '55/rxr':'RxR (en)'}


def read():
    q={}
    for k in (43,52,53,54,55):
        q.update(json.loads((X/'analysis'/f'content{k}.json').read_bytes()))
    assert set(q)==set(LABELS)
    return q


def draw(data):
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.6,6.6),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha,va='center')
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.8))
    text(.043,.956,'EVORECOVERYNAV     /     MATCHED MEMORY INPUTS',8.9,TEAL,True)
    text(.043,.892,'Does the learned switch need the earlier images?',18.5,INK,True)
    text(.043,.838,'Keep every decision. Where the rule asks for earlier views, fill the very same slots with copies of the current view.',10.7,PALE)
    line(.8)
    text(.043,.761,'Test',10.1,INK,True)
    for x,t in [( .320,'History used'),(.438,'Cold'),(.511,'Copy'),(.582,'Real'),(.687,'+ / −'),(.857,'Real minus copy (pp)')]:
        text(x,.761,t,9.85,INK,True,'center')
    line(.724)
    text(.043,.693,'Reference-assisted returns',9.9,TEAL,True)
    text(.043,.36,'From the start',9.9,TEAL,True)
    yy=[.65-i*.046 for i in range(6)]+[.316-i*.046 for i in range(3)]
    bound=max(abs(d)*100 for q in data.values() for d in q['changes']['content']['scene_bootstrap95'])
    lim=max(10,5*math.ceil((bound+.3)/5))
    ax=fig.add_axes([.765,.203,.185,.472],facecolor='none')
    ax.set(xlim=(-lim,lim),ylim=(.203,.675))
    ax.set_axis_off()
    for tick in (-lim,0,lim):
        ax.axvline(tick,color=PALE if tick==0 else GRID,lw=.8)
        text(.8575+tick/lim*.0925,.176,str(tick) if tick<=0 else f'+{tick}',9,PALE,False,'center')
    for (k,label),y in zip(LABELS.items(),yy):
        q=data[k]
        text(.043,y,label,10.25)
        text(.320,y,f"{q['requested']} / {q['n']}",10.25,PALE,False,'center')
        for x,key in [(.438,'C'),(.511,'P'),(.582,'live')]:
            text(x,y,str(q['scores'][key]['success']),10.6,TEAL if key=='live' else INK,key=='live','center')
        z=q['changes']['content']
        text(.687,y,f"{z['win']} / {z['loss']}",10.4,INK,False,'center')
        lo,hi=[100*v for v in z['scene_bootstrap95']]
        ax.plot([lo,hi],[y]*2,color=TEAL,lw=1.6)
        ax.plot(100*z['delta_sr'],y,'o',ms=6.7,color=TEAL,mec='white',mew=.75)
    line(.139)
    text(.043,.097,'Counts include all handoffs in a row. The first six rows have two views per task. The final three include tasks with no alarm.',9.9,PALE)
    text(.043,.047,'Gains and losses compare real history with copies. Intervals resample buildings, keeping all views together. Rows can share tasks.',9.9,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('content.'+ext),dpi=220)
    fig.savefig(Y/'figures/content.png',dpi=103)
    plt.close(fig)


if __name__=='__main__':draw(read())
