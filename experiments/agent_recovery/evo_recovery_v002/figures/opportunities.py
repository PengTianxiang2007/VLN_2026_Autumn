"""Show what a warning and the available responses can and cannot change."""
from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,Line2D
import csv,json
from matplotlib.patches import Rectangle

STAGES={'r2r':'R2R','open':'OpenNav','rxr':'RxR (en)'}
REASONS=['no_alarm','other','clear_sufficient','only_move']
STYLE=['#93a5af','#dce5e7',BLUE,TEAL]


def states():
    folder,=X.glob('run_*_36_*')
    assert (folder/'summary.json').exists()
    raw=json.loads((X/'analysis/opportunity36.json').read_bytes())
    with (X/'analysis/opportunity36.csv').open() as f:data=list(csv.DictReader(f))
    assert len(data)==300
    out={}
    for k in STAGES:
        g=[r for r in data if r['block']==k]
        assert len(g)==len(set(r['eid'] for r in g))==100
        a=raw[k]
        status=lambda q:q['reason'] if q['reason'] in REASONS else 'other'
        f=[q for q in g if q['native']=='0']
        fail=[sum(status(q)==r for q in f) for r in REASONS]
        assert sum(fail)==len(f)==a['native_failures']
        assert 100-sum(fail[:2])==a['best_possible']
        assert fail[3]==a['move_exclusive']['n']
        keep=a['scores']['live']
        out[k]=dict(misses=fail,solved=a['scores']['native']['s'],interrupted=a['native_success']['alarm'],
            lost=keep['hurt'],saved=keep['saved'],upper=a['best_possible'],actual=keep['s'])
        assert keep['s']==out[k]['solved']+keep['saved']-keep['hurt']
    return out


def draw(data):
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.6,5.45),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha,va='center')
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.8))
    def box(x,y,w,h,c):
        fig.add_artist(Rectangle((x,y),w,h,transform=fig.transFigure,facecolor=c,edgecolor='white',lw=.6))
    text(.043,.945,'EVORECOVERYNAV     /     ONE WARNING PER TASK',8.9,TEAL,True)
    text(.043,.863,'How many failures can a physical correction address?',18.2,INK,True)
    text(.043,.798,'Start from the original failures among 100 tasks in each set. Each bar partitions these failures by the outcomes available.',10.3,PALE)
    line(.748)
    for x,c,t in zip([.043,.202,.454,.708],STYLE,['No warning','Warned, all responses fail','Restart in place works','Only a reversal works']):
        box(x,.676,.015,.031,c)
        text(x+.020,.691,t,10.05,INK)
    for x,v in [(.043,'Data set'),(.197,'Original failures'),(.71,'Gains'),(.809,'Losses'),(.91,'Net')]:
        text(x,.59,v,10.35,INK,True,'left' if x<.6 else 'center')
    maxn=max(sum(q['misses']) for q in data.values())
    scale=.440/maxn
    for i,(s,q) in enumerate(data.items()):
        y=.506-.105*i
        text(.043,y,STAGES[s],10.8,INK,True)
        x=.197
        for j,(v,c) in enumerate(zip(q['misses'],STYLE)):
            if not v:continue
            w=v*scale
            box(x,y-.032,w,.064,c)
            text(x+w/2,y,str(v),10.1 if w>.022 else 8.4,'white' if j>=2 else INK,True,'center')
            x+=w
        text(.174,y,str(sum(q['misses'])),10.2,PALE,True,'right')
        text(.71,y,str(q['saved']),11.6,TEAL,True,'center')
        text(.809,y,str(q['lost']),11.6,SIGNAL,True,'center')
        text(.91,y,f"{q['saved']-q['lost']:+d}",11.6,INK,True,'center')
    line(.215)
    text(.043,.163,'Gains and losses use the frozen 60° rule against the original. They include side effects on tasks the original expert solved.',9.9,PALE)
    text(.043,.103,'The green segment counts failures solved by at least one tested reversal when a restart failed. It is an upper bound for this',9.9,PALE)
    text(.043,.055,'set of responses and this warning rule. Determining which response wins here requires seeing the outcomes.',9.9,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('opportunities.'+ext),dpi=220)
    fig.savefig(Y/'figures/opportunities.png',dpi=104)
    plt.close(fig)


if __name__=='__main__':draw(states())
