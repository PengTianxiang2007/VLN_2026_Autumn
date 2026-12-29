"""Summarize the registered follow-up, never the in-progress decoder trials."""
import json,math
from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,Line2D
from matplotlib.patches import Rectangle


def read():
    source=X/'run_20261227_48_first_block'
    assert (source/'initial.json').is_file() and (source/'followup.json').is_file()
    q=json.loads((source/'followup.json').read_bytes())['all']
    assert q['n']==63
    for k,v in q['comparisons'].items():
        scores={s:{a:b['success'] for a,b in ((name.split('_')[-1],u) for name,u in q['scores'].items()
                    if name.startswith(s+'_'))} for s in ['aligned','side']}
        def fixed(y):
            return y['H'+k]-y[k+k]+y['HH']-y[k+'H']
        assert math.isclose((fixed(scores['aligned'])-fixed(scores['side']))/126,v['L']['delta_sr'],abs_tol=1e-9)
        assert math.isclose(v['T']['delta_sr'],v['L']['delta_sr']+v['B']['delta_sr'],abs_tol=1e-9)
    return q


def draw(q):
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.8,6.6),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha,va='center')
    def line(y,l=.043,r=.956):fig.add_artist(Line2D([l,r],[y,y],transform=fig.transFigure,color=GRID,lw=.86))
    text(.043,.954,'EVORECOVERYNAV     /     THE FIRST GENERATED ACTION BLOCK',8.8,TEAL,True)
    text(.043,.889,'Does the visual context still matter when the first moves match?',17.8,INK,True)
    text(.043,.835,'We replay each route, force the first complete output from the column, then let the expert in the row continue.',10.7,PALE)
    line(.795)
    labels={'H':'History','C':'Cold','R':'Repeat'}
    for i,(view,title) in enumerate([('aligned','Aligned with route'),('side','90° to the side')]):
        x0=.043+i*.477
        text(x0,.750,title,11.6,INK,True)
        text(x0+.291,.749,'First block supplied by',9.9,PALE,False,'center')
        text(x0,.690,'Expert input',9.6,PALE,True)
        for k,(donor,name) in enumerate(labels.items()):
            text(x0+.198+.093*k,.690,name,10.,INK,True,'center')
        for j,(recipient,label) in enumerate(labels.items()):
            y=.624-.078*j
            text(x0,y,label,10.7,INK,True)
            for k,donor in enumerate(labels):
                x=x0+.198+.093*k
                key=view+'_'+recipient+donor
                if key not in q['scores']:
                    text(x,y,'—',11.,PALE,False,'center')
                    continue
                u=q['scores'][key]
                c=TEAL if donor==recipient else BLUE
                fig.add_artist(Rectangle((x-.044,y-.035),.088,.069,facecolor=c,alpha=.133 if c==TEAL else .085,
                                         edgecolor='none',transform=fig.transFigure))
                text(x,y,f"{u['success']} / {u['n']}",10.25,c,True,'center')
    text(.043,.397,'Green',9.85,TEAL,True)
    text(.096,.397,'Natural first block',9.85,PALE)
    text(.295,.397,'Blue',9.85,BLUE,True)
    text(.336,.397,'Block supplied by another input',9.85,PALE)
    text(.647,.397,'Each count is a final task success total.',9.85,PALE)
    line(.354)
    for x,h in [(.043,'View interaction'),(.299,'Total'),(.474,'Context at fixed block'),(.684,'Block at fixed context'),(.903,'Adjusted p')]:
        text(x,.307,h,9.9,INK,True,'left' if x==.043 else 'center')
    for j,a in enumerate(('C','R')):
        v=q['comparisons'][a]
        h=.254-.057*j
        text(.043,h,'History vs '+labels[a].lower(),10.4,INK)
        for xpos,k in [(.299,'T'),(.474,'L'),(.684,'B')]:
            text(xpos,h,f"{100*v[k]['delta_sr']:+.1f} pp",11.,TEAL if k=='L' else INK,k=='L','center')
        p=v['L']['p_scene_holm']
        text(.903,h,f'{p:.4f}' if p>=.0001 else '<0.0001',10.6,TEAL,True,'center')
    line(.149)
    text(.043,.100,'Each component averages two matched differences, then subtracts the sideways effect from the aligned effect.',9.9,PALE)
    text(.043,.047,'Two building tests for context at a fixed block, Holm adjusted. Forced outputs can conflict with the receiving session.',9.9,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('first_block.'+ext),dpi=220)
    fig.savefig(Y/'figures/first_block.png',dpi=102)
    plt.close(fig)


if __name__=='__main__':draw(read())
