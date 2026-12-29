"""An auditable handoff example. Images are unmodified simulator observations."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
import numpy as np
from contexts import X,Y,ROOT,DEST,plt,Line2D,INK,PALE,GRID,BLUE,TEAL,SIGNAL
sys.path.insert(0,str(ROOT))
from core.evo_handback import decide
from core.evo_turnback import choice

def read(path):
    return json.loads(path.read_bytes())

def source(directory):
    case=read(directory/'camera.json')['cases']['1136']
    assert case['b']==34 and case['t']==13 and case['h']==40
    logged=Y/'run_20261226_13_heading/episodes/episode-1136'
    bank=choice.empty()
    rows={}
    for prefix,expected_angle in [('aligned',15),('side',105)]:
        name=prefix+'_history'
        record=read(logged/(name+'.json'))
        arr=np.load(directory/(name+'.npy'),mmap_mode='r')
        trace=case['arms'][name]
        handback=decide(bank,frame=40,correction=trace['actions'][13:40],cutoff=34,explore=True)
        slots=handback.slots
        assert list(slots)==record['slots'] and handback.angle==expected_angle
        assert [trace['frames'][k]['rgb'] for k in slots]==record['hashes']
        assert trace['frames'][40]['rgb']==record['point']['rgb']
        result=[]
        for arm in ['original','history','repeat']:
            score=read(logged/(prefix+'_'+arm+'.json'))
            result.append((''.join('SFLR'[a] for a in score['actions'][:4]),bool(score['success'])))
        rows[prefix]=(arr,handback,result)
    assert all(np.array_equal(rows['aligned'][0][k],rows['side'][0][k]) for k in slots)
    return rows

def plot(rows):
    fig=plt.figure(figsize=(12,6.68),facecolor='white')
    left,right=.039,.961
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def path(x1,y1,x2,y2,c=GRID,w=.75,z=2):
        fig.add_artist(Line2D([x1,x2],[y1,y2],lw=w,color=c,transform=fig.transFigure,
                             solid_capstyle='butt',zorder=z))
    def rule(y):path(left,y,right,y)
    def photo(array,x,y,w):
        rh,rw=array.shape[:2]
        hh=w*12/6.68*rh/rw
        ax=fig.add_axes([x,y-hh,w,hh])
        ax.imshow(array,interpolation='antialiased')
        ax.axis('off')
        return y-hh
    arr,d,_=rows['aligned']
    text(left,.948,'EVORECOVERYNAV    /    CONTROLLED HANDOFF    /    TASK 1136',8.7,TEAL,True)
    text(left,.887,'Which frames did the expert actually receive?',18.3,INK,True)
    text(left,.841,'Four frames came from the original trajectory and four from the physical correction. Both handoffs use all eight.',10.6,PALE)
    map_x=lambda k:left+(right-left)*k/40
    axis=.753
    for a,b,s,col in [(0,13,'Expert',BLUE),(13,34,'External correction',TEAL),(34,40,'Test turns',SIGNAL)]:
        path(map_x(a)+.002,axis,map_x(b)-.002,axis,col,4.1)
        text(map_x((a+b)/2),.775,s,9.6,col,True,'center')
    for k,what,how in [(0,'0   Start','left'),(13,'13   Interruption','center'),(34,'34   History cutoff','center'),(40,'40   Release','right')]:
        text(map_x(k),.715,what,8.5,INK,True,how)
        path(map_x(k),.745,map_x(k),.763,INK,1.15)
    total=right-left
    gap=.005
    w=(total-7*gap)/8
    for j,i in enumerate(d.slots):
        col=BLUE if i<13 else TEAL
        x=left+(w+gap)*j
        low=photo(arr[i],x,.679,w)
        path(x,.679,x+w,.679,col,2.8)
        text(x+w/2,low-.029,'Frame '+str(i),8.6,col,True,'center')
    rule(.469)
    text(left,.427,'Camera at release',10,INK,True)
    text(.245,.427,'Net turn after last forward step',10,INK,True)
    for x,s in zip((.58,.733,.887),['No history','Eight old frames','Repeat current']):
        text(x,.427,s,10,INK,True,'center')
    for j,(prefix,(array,handback,outcomes)) in enumerate(rows.items()):
        y=.395-.159*j
        photo(array[40],left,y,.108)
        text(.165,y-.066,['Aligned','Side'][j],9.9,INK,True)
        text(.245,y-.052,f'{handback.angle}°',14.4,INK,True)
        text(.245,y-.101,['At most 45°','More than 45°'][j],9.6,PALE)
        for x,(seq,won) in zip((.58,.733,.887),outcomes):
            text(x,y-.051,' '.join(seq),10.1,INK,True,'center')
            text(x,y-.098,'Success' if won else 'Failure',10,TEAL if won else SIGNAL,True,'center')
    rule(.071)
    text(left,.032,'Actions F, L and R mean forward, left and right. Outcomes follow full rollouts. This post-hoc example did not train the selector.',9.45,PALE)
    matplotlib=__import__('matplotlib')
    with matplotlib.rc_context({'pdf.fonttype':42}):
        fig.savefig(DEST/'slots.pdf',metadata={'CreationDate':None})
    fig.savefig(DEST/'slots.png',dpi=166)
    fig.savefig(Y/'figures/slots.png',dpi=100)
    plt.close(fig)

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('directory',type=Path)
    plot(source(p.parse_args().directory))
