"""One true return point, two camera headings and the actual consequences of the transfer."""
import csv
from case498 import X,Y,ROOT,Walker,project,dump,Path,json,np,plt,matplotlib,Line2D,Circle,patheffects
from contexts import INK,PALE,BLUE,GRID,TEAL,SIGNAL,DEST
import sys,math
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(X/'run_20261226_05_transfer'))
from partition import task_list
from core.evo_turnback.arc import bearing
from core.evo_turnback.revisit import observed

def geometry():
    task=task_list()[0]['1136']
    p=Y/'run_20261226_12_resume/second/episode-1136'
    a=json.loads((p/'scored.json').read_bytes())
    f=Y/'run_20261226_22_facing/dev/episodes/episode-1136'
    dirs={arm:json.loads((f/(arm+'.json')).read_bytes()) for arm in ['V','B']}
    dirs.update(a['outcomes'])
    with (X/'run_20261226_22_facing/dev.csv').open() as stream:
        metrics=next(r for r in csv.DictReader(stream) if r['eid']=='1136')
    w=Walker(ROOT)
    raw={}
    t,b=a['steps'],a['anchor']['frame']
    assert t==28 and b==4 and a['choice']=='D'
    info={'eid':'1136','seed':100,'scene':dirs['A']['scene'],'t':t,'b':b,'instruction':a['instruction'],
          'selected12':a['choice'],'arms':{}}
    route=task['reference_path']
    for k,v in dirs.items():
        xyz=np.array(w.replay(task,v['actions'],v))
        raw[k]=xyz
        assert np.ptp(xyz[:,1])<.25,(k,np.ptp(xyz[:,1]))
        q=dict(steps=len(v['actions']),success=v['success'],spl=v['spl'],end=w.geodesic(xyz[-1]))
        if k in 'HV':
            h=v['handback']
            back=v['actions'][t:h]
            yaw=observed(v['actions'][:h],'').yaw
            q.update(h=h,back=back,yaw=yaw,alarm_angle=bearing(back),slots=v['slots'],
                     dt=project(xyz[t],route)[0],dh=project(xyz[h],route)[0],remain=w.geodesic(xyz[h]),
                     revisit=metrics[k+'_revisit'],near=metrics[k+'_alarm'],first=v['actions'][h:h+4])
        info['arms'][k]=q
    u=info['arms']['V']['h']
    assert u==56 and info['arms']['H']['h']==66
    assert dirs['V']['actions'][:u]==dirs['H']['actions'][:u]
    assert np.array_equal(raw['V'][:u+1],raw['H'][:u+1])
    assert np.max(np.linalg.norm(raw['H'][u:u+11]-raw['H'][u],axis=1))<1.e-5
    assert dirs['V']['slots']==dirs['H']['slots']
    from habitat_sim.utils.common import quat_rotate_vector,quat_from_coeffs
    face=quat_rotate_vector(quat_from_coeffs(np.asarray(task['start_rotation'])),np.array([0.,0.,-1.]))
    for k in 'HV':
        r=info['arms'][k]
        yaw=math.atan2(-face[0],-face[2])+r['yaw']*math.pi/12.
        r['dir']=[-math.sin(yaw),math.cos(yaw)]
    info['arms']['H']['route_error']=float(metrics['angle_before'])
    info['arms']['V']['route_error']=float(metrics['angle_after'])
    res=.02
    lo,hi=w.nav.get_bounds()
    mask=w.nav.get_topdown_view(res,float(raw['V'][u][1]),.2)
    extent=[lo[0],lo[0]+res*mask.shape[1],-lo[2]-res*mask.shape[0],-lo[2]]
    def xy(x):return np.asarray(x)[...,[0,2]]*np.array([1,-1])
    return {k:xy(x) for k,x in raw.items()},xy(route),xy(w.goal),mask,extent,info


def main():
    from matplotlib.patches import FancyArrowPatch
    raw,route,goal,mask,extent,info=geometry()
    h,v=info['arms']['H'],info['arms']['V']
    t=info['t']
    assert (t,h['h'],v['h'],h['success'],v['success'])==(28,66,56,0,1)
    assert (h['revisit'],h['near'])==('8','17') and v['revisit']==''
    assert h['back']==v['back']+'L'*10
    assert info['arms']['A']['success']==info['arms']['D']['success']==0
    dump(X/'figures/heading_case.json',info)
    fig=plt.figure(figsize=(11.4,6.22),facecolor='white')
    def note(x,y,s,sz=10,c=INK,bold=False,ha='left'):
        fig.text(x,y,s,fontsize=sz,color=c,fontweight='bold' if bold else 'normal',ha=ha,fontfamily='DejaVu Sans')
    def rule(x,y,x2,y2):
        fig.add_artist(Line2D([x,x2],[y,y2],lw=.8,transform=fig.transFigure,color=GRID))
    note(.044,.951,'EVORECOVERYNAV     /     DEVELOPMENT CASE 1136',8.8,TEAL,True)
    note(.044,.89,'Ten turns at the handback point change the outcome',18.4,INK,True)
    note(.044,.844,'Both replays retrace 28 actions to the same point, 9.98 m from the goal. The expert receives the same earlier views.',10.55,PALE)
    ax=fig.add_axes([.044,.211,.617,.59])
    ax.imshow(mask,cmap=matplotlib.colors.ListedColormap(['#e7eef1','#ffffff']),vmin=0,vmax=1,
              extent=extent,interpolation='nearest',origin='upper',zorder=0)
    ax.set(xlim=(2.15,15.9),ylim=(-2.77,5.83))
    ax.set_aspect('equal')
    ax.set_xticks([]);ax.set_yticks([])
    for spine in ax.spines.values():spine.set_color(GRID)
    pos=raw['V'][v['h']]
    def draw(x,c,lw=2.35,ls='-',z=3,white=True):
        line,=ax.plot(*np.asarray(x).T,color=c,lw=lw,ls=ls,zorder=z,solid_capstyle='round')
        if white:line.set_path_effects([patheffects.Stroke(linewidth=lw+1.6,foreground='white'),patheffects.Normal()])
    def dot(x,c,mark='o',size=60):
        ax.scatter(*x,s=size,marker=mark,c=c,edgecolors='white',linewidths=1,zorder=12)
    def label(x,text,delta,col=INK,ha='left'):
        l=ax.annotate(text,xy=x,xytext=delta,textcoords='offset points',ha=ha,va='center',
                fontsize=9.25,fontweight='bold',color=col,zorder=14)
        l.set_path_effects([patheffects.Stroke(linewidth=2.8,foreground='white'),patheffects.Normal()])
    draw(raw['V'][t:v['h']+1],BLUE,5.2,z=2)
    draw(raw['H'][h['h']:],SIGNAL)
    draw(raw['V'][v['h']:],TEAL)
    draw(route,'#63717e',1.4,(0,(3,3)),z=5,white=True)
    for k,c in [('H',SIGNAL),('V',TEAL)]:
        u=info['arms'][k]
        d=np.array(u['dir'])
        start=pos+d*.11
        end=pos+d*1.36
        for color,scale,w in [('white',20,5.7),(c,17,3.5)]:
            ax.add_patch(FancyArrowPatch(start,end,arrowstyle='-|>',color=color,mutation_scale=scale,
                                      linewidth=w,zorder=9,shrinkA=0,shrinkB=0))
    dot(raw['V'][t],BLUE,'o',76)
    dot(pos,INK,'o',78)
    dot(goal,INK,'*',172)
    dot(raw['H'][-1],SIGNAL,'s',60)
    dot(raw['V'][-1],TEAL,'s',60)
    label(raw['V'][t],'Alarm',(-2,14),BLUE,'center')
    label(pos,'Handback',(10,-19))
    label(goal,'Goal',(-13,0),INK,'right')
    label(raw['H'][-1],'STOP',(10,-4),SIGNAL)
    label(raw['V'][-1],'STOP',(-9,-13),TEAL,'right')
    draw([[2.73,-2.18],[4.73,-2.18]],INK,1.75,z=9)
    label([3.73,-2.18],'2 m',(0,9),INK,'center')
    x=.697
    note(x,.764,'RESTORE THE OLD VIEW',9.4,SIGNAL,True)
    note(x,.699,'10 left turns',14.4,INK,True)
    note(x,.648,'First plan     L   F   F   F',10.2,PALE)
    note(x,.601,'Old deviation revisited in 8 steps',9.7,INK)
    note(x,.551,f"Failure     /     {h['end']:.2f} m from goal",10.1,SIGNAL,True)
    rule(x,.51,.956,.51)
    note(x,.464,'HAND BACK ON ARRIVAL',9.4,TEAL,True)
    note(x,.401,'No extra turns',14.4,INK,True)
    note(x,.35,'First plan     F   F   F   F',10.2,PALE)
    note(x,.303,'No revisit in the next 32 steps',9.7,INK)
    note(x,.253,f"Success   /     {v['end']:.2f} m from goal",10.1,TEAL,True)
    keys=[(.045,BLUE,'Retrace',4.2,'-'),(.202,SIGNAL,'Old heading',2.5,'-'),(.385,TEAL,'Arrival heading',2.5,'-'),(.58,'#63717e','Reference route',1.4,'--')]
    for left,color,s,width,style in keys:
        fig.add_artist(Line2D([left,left+.025],[.16,.16],transform=fig.transFigure,lw=width,color=color,ls=style))
        note(left+.033,.151,s,9.1,INK)
    rule(.044,.124,.956,.124)
    note(.044,.078,'Both branches use the original instruction and eight visual slots from four earlier frames. L = turn left 15°; F = advance 0.25 m.'.replace('; F','  •  F'),9.1,PALE)
    note(.044,.037,'Selected paired replays from experiments 12 and 22. The deployed in-place restart and the original expert both failed.',9.1,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('heading_case.'+ext),dpi=210)
    fig.savefig(Y/'figures/heading_case.png',dpi=108)
    plt.close(fig)


if __name__=='__main__':main()
