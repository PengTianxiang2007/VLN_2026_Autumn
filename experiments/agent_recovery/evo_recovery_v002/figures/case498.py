"""Plot observed paths on the navmesh. No goal data is visible to the controller."""
from pathlib import Path
import sys
import json
import gzip
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Circle
from matplotlib import patheffects
X=Path(__file__).resolve().parents[1]
ROOT=X.parents[2]
Y=ROOT/'outputs'/X.relative_to(ROOT/'experiments')
sys.path.insert(0,str(X))
from geometry import Walker
from paired import project,dump
DEST=ROOT.parents[2]/'EvoRecoveryNav/figures'
SIGNAL='#c15732'
TEAL='#087969'
BLUE='#3565a3'
INK='#152c3a'
PALE='#536e79'
LIGHT='#e6edef'
GOLD='#db912d'


def data():
    s=json.loads((Y/'run_20261226_12_resume/first/episode-498/scored.json').read_bytes())
    assert s['choice']=='D' and s['seed']==100 and s['steps']==32
    assets=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN'
    task=next(x for x in json.load(gzip.open(assets/'r2r/val_unseen/val_unseen.json.gz'))['episodes']
              if str(x['episode_id'])=='498')
    w=Walker(ROOT)
    raw={};result={}
    for label,u in s['outcomes'].items():
        xyz=np.array(w.replay(task,u['actions'],u))
        raw[label]=xyz
        assert np.ptp(xyz[:,1])<.04
        result[label]=dict(start=u['handback'],end=u['steps'],status=u['success'],spl=u['spl'],
                           feedback=u['feedback'],distance=w.geodesic(xyz[-1]))
    h=s['outcomes']['P']['handback']
    t=s['steps']
    assert h==84==s['outcomes']['H']['handback']
    assert np.array_equal(raw['H'][:h+1],raw['P'][:h+1])
    assert all(v['feedback']=='relapse' for k,v in result.items() if k in ('P','H'))
    assert result['H']['status']==1 and result['P']['status']==0
    ref=np.array(task['reference_path'])
    def xy(a):return np.asarray(a)[...,[0,2]]*np.array([1.,-1.])
    # Rasterize only the floor holding the trajectories. Display in metric world coordinates.
    res=.02
    lo,hi=w.nav.get_bounds()
    occupancy=w.nav.get_topdown_view(res,float(ref[0,1]),.16)
    extent=[lo[0],lo[0]+res*occupancy.shape[1],-lo[2]-res*occupancy.shape[0],-lo[2]]
    crop=np.s_[max(0,int((-3-lo[2])/res)):int((11-lo[2])/res),
               max(0,int((-2-lo[0])/res)):int((9-lo[0])/res)]
    mask=occupancy[crop]
    extent=[lo[0]+crop[1].start*res,lo[0]+crop[1].stop*res,
            -lo[2]-crop[0].stop*res,-lo[2]-crop[0].start*res]
    q=raw['P']
    info=dict(eid='498',seed=100,scene=s['outcomes']['A']['scene'],selected=s['choice'],
              trigger=t,handback=h,replayed_arm=result,
              before=project(q[t],ref)[0],after=project(q[h],ref)[0],remaining=w.geodesic(q[h]),
              history=s['outcomes']['H']['slots'])
    dump(X/'figures/case498.json',info)
    return {a:xy(v) for a,v in raw.items()},xy(ref),xy(w.goal),mask,extent,info


def main():
    raw,ref,goal,mask,extent,info=data()
    t,h=info['trigger'],info['handback']
    q=raw['H']
    fig=plt.figure(figsize=(11.4,6.12),facecolor='white')
    font=dict(fontfamily='DejaVu Sans')
    def note(x,y,s,sz=10,c=INK,bold=False,ha='left'):
        fig.text(x,y,s,fontsize=sz,color=c,fontweight='bold' if bold else 'normal',ha=ha,**font)
    note(.045,.956,'EVORECOVERYNAV     /     DEVELOPMENT CASE 498',8.8,TEAL,True)
    note(.045,.89,'One physical return, two different endings',19.5,INK,True)
    note(.045,.843,'The expert gets the same view, heading, route instruction and 416 remaining actions in both replays.',11,PALE)
    labels=[('1    Retrace the route','52 external actions',BLUE),
            ('2    Restart from one view','STOP at 4.89 m   /   failure',SIGNAL),
            ('3    Restore earlier views','STOP at 1.26 m   /   success',TEAL)]
    for i,(title,line,color) in enumerate(labels):
        x=.044+i*.313
        note(x+.139,.778,title,11,INK,True,'center')
        ax=fig.add_axes([x,.249,.278,.503],facecolor='#fafbfc')
        ax.imshow(mask,cmap=matplotlib.colors.ListedColormap([LIGHT,'#ffffff']),
                  vmin=0,vmax=1,extent=extent,interpolation='nearest',origin='upper',zorder=0)
        ax.set(xlim=(-1.25,8.05),ylim=(-10.,2.5))
        ax.set_aspect('equal')
        ax.set_xticks([]);ax.set_yticks([])
        for spine in ax.spines.values():spine.set_color('#d4dfe2')
        def path(p,c,lw=2.2,style='-',z=2,white=True):
            line,=ax.plot(*p.T,lw=lw,color=c,ls=style,solid_capstyle='round',zorder=z)
            if white:line.set_path_effects([patheffects.Stroke(linewidth=lw+1.6,foreground='white'),patheffects.Normal()])
        def point(p,marker,c,size=54):
            ax.scatter(*p,s=size,marker=marker,c=c,edgecolors='white',linewidths=1,zorder=7)
        def label(p,s,o,c=INK,ha='left'):
            a=ax.annotate(s,p,xytext=o,textcoords='offset points',color=c,ha=ha,va='center',
                          fontsize=8.2,fontweight='bold',zorder=10)
            a.set_path_effects([patheffects.withStroke(linewidth=2.8,foreground='white')])
        path(ref,'#667a84',1.9,(0,(2.4,2.6)),1)
        point(goal,'*',INK,145)
        if i==0:
            # White gaps in the solid retrace mark the shared pre-alarm path.
            path(q[:t+1],GOLD,5.2,z=3)
            path(q[t:h+1],BLUE,2.3,z=4,white=False)
            point(q[t],'D',GOLD,51)
            label(q[t],'Alarm',(-2,15),INK,'right')
            label(q[t],'3.89 m off',(-2,5),INK,'right')
            label(goal,'Goal',(10,-2))
            ax.annotate('',q[50],xytext=q[45],arrowprops=dict(arrowstyle='->',color=BLUE,lw=1.7))
        else:
            a='P' if i==1 else 'H'
            points=raw[a][h:]
            path(points,color,2.55,z=5)
            point(points[-1],'X' if i==1 else 'o',color,79)
            if i==1:label(points[-1],'STOP',(4,11),color)
            else:label(points[-1],'STOP',(7,0),color)
            label(goal,'Goal',(10,-2))
        point(q[h],'s',BLUE,60)
        label(q[h],'Handoff',(8,-1),BLUE)
        path(np.array([[-.65,-9.23],[1.35,-9.23]]),PALE,1.4,z=9)
        label((.35,-9.23),'2 m',(0,8),PALE,'center')
        note(x+.139,.207,line,10.4,color,True,'center')
    fig.add_artist(Line2D([.045,.955],[.167,.167],transform=fig.transFigure,color='#cedcde',lw=.9))
    note(.046,.121,'The distance to the route fell from 3.89 m to 0.12 m. Both replays progressed within 16 actions. The judge flagged both.',9.5)
    note(.046,.075,'Dashed line = reference route. Shading marks non-navigable floor. Distances at STOP are geodesic. Success requires STOP within 3 m.',8.6,PALE)
    note(.046,.037,'These are two controlled alternatives. The deployed G0 choice was an in-place reset and failed. This example was selected for illustration.',8.6,PALE)
    for ext in ('pdf','png'):
        fig.savefig(DEST/('case498.'+ext),dpi=210)
    fig.savefig(Y/'figures/preview498.png',dpi=108)
    plt.close(fig)
    print('Wrote case498 with paired physical prefix and final distances.')


if __name__=='__main__':main()
