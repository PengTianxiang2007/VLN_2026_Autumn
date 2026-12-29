"""An illustrative interaction, selected after observing the paired outcome. Raw frames are local."""
from case498 import X,Y,ROOT,Walker,Path,gzip,os,np,json,matplotlib,plt,Line2D,Circle,dump
from contexts import INK,TEAL,BLUE,GRID,PALE,SIGNAL,DEST
from PIL import Image
from matplotlib.patches import FancyArrowPatch
from matplotlib.colors import ListedColormap
from hashlib import sha256
from pathlib import Path
import csv

ID='1136'
SRC='run_20261226_13_heading'
RAW=Y/SRC/'episodes/episode-1136'
CAP=Y/'figures/rgb1136'
NAMES=['aligned','side']


def physical():
    split=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    ep=next(t for t in json.load(gzip.open(split))['episodes'] if str(t['episode_id'])==ID)
    control=next(v for v in json.loads((Y/SRC/'heading.json').read_text()) if v['eid']==ID)
    with (X/SRC/'paired.csv').open() as f:
        subjects=[r for r in csv.DictReader(f) if r['src']=='new' and not int(r['capped']) and
                  [r[a+'_'+b] for a in NAMES for b in ('original','history')]==list('0110')]
    assert [v['eid'] for v in subjects]==[ID]
    w=Walker(ROOT)
    paths={}
    case=dict(eid=ID,t=control['t'],h=control['h'],physical=40,instruction=control['original'].strip(),
              goal_dist=control['goal_dist'],native=control['native'],seed=100,arms={})
    for state in NAMES:
        for a in ('original','history','repeat'):
            key=state+'_'+a
            r=json.loads((RAW/(key+'.json')).read_text())
            acts=control['actions']+[2]*3+[3 if state=='aligned' else 2]*3+r['actions']
            seq=''.join('SFLR'[i] for i in acts)
            xyz=np.array(w.replay(ep,seq,r))
            assert np.max(abs(xyz-np.array(r['xyz'])))<.0001
            assert np.ptp(xyz[:,1])<.11 and seq[-1]=='S' and len(seq)<500
            paths[key]=xyz[:,[0,2]]*[1.,-1.]
            case['arms'][key]=dict(initial=seq[40:44],steps=len(seq),rgb=r['point']['rgb'],
                    success=r['success'],spl=r['spl'],distance=w.geodesic(xyz[-1]))
    assert all(np.allclose(x[:41],paths['aligned_original'][:41]) for x in paths.values())
    resolution=.025
    lo,hi=w.nav.get_bounds()
    grid=w.nav.get_topdown_view(resolution,ep['reference_path'][0][1],.17)
    extent=[lo[0],lo[0]+grid.shape[1]*resolution,-lo[2]-grid.shape[0]*resolution,-lo[2]]
    dump(X/'figures/resume1136.json',case)
    return case,paths,grid,extent,np.array(ep['reference_path'])[:,[0,2]]*[1.,-1.]


def main():
    case,paths,grid,extent,ref=physical()
    data=case['arms']
    fig=plt.figure(figsize=(11.6,7.48),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=0,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha)
    def rule(y):fig.add_artist(Line2D([.041,.957],[y,y],transform=fig.transFigure,color=GRID,lw=.85))
    text(.041,.958,'EVORECOVERYNAV    /    A CONTROLLED RETURN    /    TASK 1136',8.8,TEAL,1)
    text(.041,.893,'One return point, two opposite effects of visual history',18.9,INK,1)
    text(.041,.849,'“'+case['instruction']+'”',11.3,PALE)
    rule(.819)
    for i,state in enumerate(NAMES):
        y=.772-.334*i
        text(.041,y,('A    Aligned','B    90° to the left')[i],11.5,INK,1)
        sx=.266
        a=fig.add_axes([.041,y-.252,.202,.234])
        with Image.open(CAP/(state+'.png')) as view:
            assert sha256(view.tobytes()).hexdigest()==data[state+'_original']['rgb']
            a.imshow(view)
        a.set_axis_off()
        ax=fig.add_axes([sx,y-.256,.427,.291])
        ax.imshow(grid,extent=extent,origin='upper',cmap=ListedColormap(['#e7edef','#fbfcfb']),interpolation='nearest')
        ax.set(xlim=(-3.5,16.6),ylim=(-2.86,7.65))
        ax.set_axis_off()
        ax.plot(*ref.T,'--',lw=1.7,c='#71848a')
        anchor=paths[state+'_original'][40]
        for arm,c in [('original',BLUE),('history',TEAL)]:
            p=paths[state+'_'+arm][40:]
            ax.plot(*p.T,lw=2.45,color=c,solid_capstyle='round')
            ax.plot(*p[-1],marker='o',mec='white',mew=1.05,ms=7.4,c=c)
        ax.plot(*ref[-1],marker='*',c=SIGNAL,ms=12.5,mec='white',mew=.75)
        vec=np.array([0,1]) if i else np.array([1,0])
        ax.plot(*anchor,marker='o',c=INK,ms=7.2,mec='white',mew=.9,zorder=5)
        ax.add_patch(FancyArrowPatch(anchor,anchor+vec*1.57,color=INK,arrowstyle='-|>',mutation_scale=13,lw=2,zorder=6))
        ax.plot([-2.6,-.6],[-1.92,-1.92],c=PALE,lw=1.35)
        ax.text(-1.6,-1.52,'2 m',fontsize=8.1,c=PALE,ha='center')
        text(.718,y,'Input',9.5,PALE,1)
        text(.84,y,'First 4',9.5,PALE,1,'center')
        text(.957,y,'Stop error',9.5,PALE,1,'right')
        for j,(arm,name,col) in enumerate([('original','Cold',BLUE),('history','History',TEAL),('repeat','Repeat',PALE)]):
            d=data[state+'_'+arm]
            q=y-.063*(j+1)
            text(.718,q,name,10.1,col,1)
            text(.84,q,d['initial'],9.6,INK,0,'center')
            text(.957,q,f"{d['distance']:.2f} m",10.2,TEAL if d['success'] else SIGNAL,1,'right')
        text(.718,y-.246,'Success requires STOP within 3 m.',8.5,PALE)
        if not i:rule(y-.289)
    rule(.15)
    for x,name,c,ls in [(.043,'Cold start',BLUE,'-'),(.205,'Real history',TEAL,'-'),(.375,'Reference path','#71848a','--')]:
        fig.add_artist(Line2D([x,x+.035],[.107,.107],color=c,lw=2.4,ls=ls,transform=fig.transFigure))
        text(x+.042,.10,name,9.2,c,1)
    text(.574,.10,'★',12,SIGNAL,1)
    text(.596,.10,'Goal',9.2,SIGNAL,1)
    text(.681,.1,'Arrow shows the camera at handoff.',9.1,INK)
    text(.041,.058,'Same correction, six turns, same eight earlier frames and 460 actions left. F moves forward. L and R turn 15°. Repeat uses eight copies of the current view.',8.8,PALE)
    text(.041,.022,'This task was selected after scoring to illustrate the reversal. Lines show the two primary continuations. Both photos are simulator observations.',8.8,PALE)
    for ext in ('png','pdf'):fig.savefig(DEST/('resume1136.'+ext),dpi=202)
    fig.savefig(Y/'figures/resume1136.png',dpi=100)
    plt.close(fig)


if __name__=='__main__':main()
