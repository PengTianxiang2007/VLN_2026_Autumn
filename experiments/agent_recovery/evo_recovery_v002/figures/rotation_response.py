"""Four preassigned camera orientations, identical release positions, two recipients."""
import csv,sys,math
from collections import Counter,defaultdict
from statistics import mean
from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,Line2D
sys.path.insert(0,str(X))
from paired import describe,compare,table,dump

VIEWS=dict(aligned=0,deg30=30,deg60=60,side=90)
ARMS=['original','history','repeat','chosen']
MODELS=['StreamVLN','ASENA-VLN']


def observed(n):
    d,=X.glob('run_*_'+str(n)+'_*')
    assert (d/'summary.json').exists(),n
    with (d/('choices.csv' if n==43 else 'conditions.csv')).open() as f:
        return list(csv.DictReader(f))


def collect():
    records=[]
    match={}
    for n in (43,53,54):
        data=observed(n)
        name=MODELS[int(n==54)]
        assert len(data)==(252 if n==54 else 126)
        for r in data:
            e,v=r['eid'],r['state']
            assert r['seed']=='100' and r['chosen_arm']==r['policy']==r['fixed_rule_arm']
            row=dict(model=name,eid=e,scene=r['scene'],seed=100,view=v,rotation=VIEWS[v],angle=int(r['angle']),
                     policy=r['policy'],native=int(r['native']),native_spl=float(r['native_spl']),moves=int(r['moves']))
            for a in ARMS:
                row[a]=int(r[a])
                row[a+'_spl']=float(r[a+'_spl'])
            assert row['chosen']==row[row['policy']]
            if n!=54:
                assert (e,v) not in match
                match[e,v]=row
            else:
                src=match[e,v]
                assert all(src[k]==row[k] for k in ('scene','angle','moves','policy'))
                assert all(src[k]==int(r['stream_'+k]) for k in ARMS[:3])
            records.append(row)
    assert len(match)==252
    assert len(set((r['model'],r['eid'],r['view']) for r in records))==len(records)==504
    return records


def summary(records):
    by=defaultdict(list)
    for r in records:by[r['model'],r['view']].append(r)
    out={}
    for name in MODELS:
        out[name]={}
        for v in VIEWS:
            g=by[name,v]
            assert len(g)==len(set(r['eid'] for r in g))==63
            q={a:describe(g,a) for a in ['native']+ARMS}
            q['decisions']=Counter(r['policy'] for r in g)
            q['paired']={a:compare(g,'original',a,ci=True) for a in ['history','repeat','chosen']}
            out[name][v]=q
    return out


def draw(results):
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.6,5.7),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha,va='center')
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.8))
    text(.043,.949,'EVORECOVERYNAV     /     A CHANGE OF RECIPIENT',8.9,TEAL,True)
    text(.043,.875,'What changes when another expert takes control?',19.,INK,True)
    text(.043,.813,'Same 63 release positions and six turns per condition. Each point is the success difference from a cold start.',10.6,PALE)
    line(.77)
    text(.043,.719,'Effect in percentage points',10.0,INK,True)
    for x,c,label,sym in [(.464,TEAL,'Earlier views','o'),(.702,BLUE,'Repeated current view','s')]:
        fig.add_artist(Line2D([x],[.72],transform=fig.transFigure,marker=sym,color=c,ms=7))
        text(x+.017,.719,label,10.1,c,True)
    bound=max(abs(v)*100 for group in results.values() for q in group.values()
              for a in ['history','repeat'] for v in q['paired'][a]['scene_bootstrap95'])
    lim=max(40,math.ceil((bound+3)/20)*20)
    for i,name in enumerate(MODELS):
        left=.093+i*.476
        text(left,.65,name,11.6,INK,True)
        ax=fig.add_axes([left,.291,.375,.31])
        ax.set(xlim=(-.44,3.44),ylim=(-lim,lim))
        ax.set_xticks(range(4),[str(n)+'°' for n in VIEWS.values()])
        ticks=[-lim,-lim/2,0,lim/2,lim]
        ax.set_yticks(ticks,[f'{int(k):+}' if k else '0' for k in ticks])
        ax.tick_params(axis='both',labelsize=9.5,length=0,pad=5,colors=PALE)
        ax.grid(axis='y',lw=.7,color=GRID)
        ax.axhline(0,color=PALE,lw=1)
        for s in ax.spines.values():s.set_visible(False)
        for j,v in enumerate(VIEWS):
            q=results[name][v]
            for label,col,shift,sym in [('history',TEAL,-.087,'o'),('repeat',BLUE,.087,'s')]:
                d=q['paired'][label]
                y=d['delta_sr']*100
                low,high=[100*u for u in d['scene_bootstrap95']]
                x=j+shift
                ax.plot([x,x],[low,high],lw=1.5,color=col,solid_capstyle='round')
                ax.plot(x,y,marker=sym,ms=7.4,color=col,markeredgecolor='white',markeredgewidth=.8)
            counts=' / '.join(str(q[a]['success']) for a in ARMS[:3])
            ax.text(j,-.24,counts,transform=ax.get_xaxis_transform(),ha='center',va='center',fontsize=9.6,
                    color=INK,fontweight='bold')
    line(.161)
    text(.043,.115,'Counts below each view',10.,INK,True)
    text(.261,.115,'Cold / earlier views / repetition. Bars show 95% building bootstrap intervals at each angle.',9.7,PALE)
    text(.043,.05,'Same physical prefixes, distinct cameras and native history samplers. All 63 routes originated with StreamVLN.',9.8,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('rotation_response.'+ext),dpi=220)
    fig.savefig(Y/'figures/rotation_response.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':
    rr=collect()
    result=summary(rr)
    dest=X/'analysis'
    table(dest/'rotation_response.csv',rr)
    dump(dest/'rotation_response.json',result)
    draw(result)
    for name,g in result.items():
        print(name,[(v,[q[a]['success'] for a in ARMS]) for v,q in g.items()])
