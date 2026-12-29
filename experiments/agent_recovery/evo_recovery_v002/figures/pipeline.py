"""Pair the four existing controllers; never select a branch or re-estimate counts."""
import csv
import sys
import math

from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,Line2D
sys.path.insert(0,str(X))
from paired import compare,table,dump
from analysis.connectivity import connected


STAGES={'r2r':'R2R', 'open':'OpenNav', 'rxr':'RxR (en)'}
PATH={'restart':('native','clear'), 'reverse':('clear','original'),
      'handoff':('original','live'), 'all':('native','live')}
ARMS=('native','clear','original','live')


def observed():
    root,=X.glob('run_*_55_*')
    assert (root/'summary.json').exists(), 'Wait until full scoring.'
    with (root/'paired.csv').open() as f:
        data=list(csv.DictReader(f))
    assert len(data)==300
    seen=set()
    output=[]
    for r in data:
        identity=r['block'],r['eid'],r['seed']
        assert identity not in seen and r['seed']=='100'
        seen.add(identity)
        row={key:r[key] for key in ['block','eid','seed','scene','choice']}
        for key in ('alarm','physical','aligned','eligible','moves'):
            row[key]=int(r[key])
        row['connected']=int(connected(row))
        row['eligible']*=row['connected']
        assert row['eligible']<=row['physical']<=row['alarm']
        for key in ARMS:
            row[key]=int(r[key])
            row[key+'_spl']=float(r[key+'_spl'])
        if row['choice']!='history':
            for tail in ('','_spl'):assert row['original'+tail]==row['live'+tail]
        for name,(base,ctrl) in PATH.items():
            for ext in ('','_spl'):
                row['diff_'+name+ext]=row[ctrl+ext]-row[base+ext]
        for ext in ('','_spl'):
            assert abs(sum(row['diff_'+k+ext] for k in ('restart','reverse','handoff'))
                       -row['diff_all'+ext])<1e-8
        # Both runs use identical references in aligned rows. Numerical or hardware
        # differences in the unmodified part are reported and are never discarded.
        row['cross_run_difference']=int((not row['physical'] and
            (row['diff_reverse'] or abs(row['diff_reverse_spl'])>1e-7)) or
            (not row['alarm'] and (row['diff_restart'] or abs(row['diff_restart_spl'])>1e-7)))
        output.append(row)
    return output


def aggregate(records):
    answers={}
    for s in STAGES:
        data=[r for r in records if r['block']==s]
        assert len(data)==100
        def summarize(a):
            return dict(n=len(a),history=sum(r['choice']=='history' for r in a),
                        changes={k:compare(a,*pair,ci=True) for k,pair in PATH.items()})
        part={'whole':data,'matched':[r for r in data if r['aligned']],
              'unmatched':[r for r in data if not r['aligned']],
              'no_alarm':[r for r in data if not r['alarm']],
              'no_plan':[r for r in data if r['alarm'] and not r['physical']],
              'physical':[r for r in data if r['physical']],
              'eligible':[r for r in data if r['eligible']],
              'other_plan':[r for r in data if r['physical'] and not r['eligible']]}
        assert len(part['no_alarm'])+len(part['no_plan'])+len(part['physical'])==100
        ans={k:summarize(v) for k,v in part.items()}
        ans['different_inactive']=[r['eid'] for r in data if r['cross_run_difference']]
        answers[s]=ans
        print(s, 'matched',ans['matched']['n'],'inactive mismatch',ans['different_inactive'],
              'wins/losses',[(k,v['win'],v['loss']) for k,v in ans['whole']['changes'].items()])
    return answers


def draw(results):
    plt.rcParams['pdf.fonttype']=42
    fig=plt.figure(figsize=(11.6,5.2),facecolor='white')
    def text(x,y,s,size=10,c=INK,b=False,ha='left'):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if b else 'normal',ha=ha,va='center')
    def line(y):fig.add_artist(Line2D([.043,.956],[y,y],transform=fig.transFigure,color=GRID,lw=.8))
    text(.043,.945,'EVORECOVERYNAV     /     PAIRED NAVIGATION',8.9,TEAL,True)
    text(.043,.864,'Which part of recovery changed task success?',18.8,INK,True)
    text(.043,.795,'Follow each column down. The first three differences sum to the last. Each data set contains 100 complete tasks.',10.6,PALE)
    line(.741)
    text(.043,.682,'One change at a time',10.2,INK,True)
    stages=list(results.values())
    for j,s in enumerate(STAGES):
        x=.358+j*.234
        text(x,.682,STAGES[s],10.7,INK,True,'center')
        text(x+.096,.682,'+ / −',9.4,PALE,True,'center')
    rows=[.586,.493,.400,.287]
    for i,label in enumerate(['Restart at the alarm','Reverse, then restart','Choose the visual input','Total vs original']):
        text(.043,rows[i],label,10.55,TEAL if i==2 else INK,i>=2)
    intervals=[d for s in stages for v in s['whole']['changes'].values() for d in v['scene_bootstrap95']]
    lim=max(10,5*math.ceil(max(abs(v)*100 for v in intervals)/5))
    line(.344)
    for j,s in enumerate(stages):
        x=.358+j*.234
        ax=fig.add_axes([x-.071,.238,.142,.398],facecolor='none')
        ax.set(xlim=(-lim-.7,lim+.7),ylim=(.238,.636))
        ax.set_axis_off()
        ax.axvline(0,color=PALE,lw=.9)
        for i,key in enumerate(PATH):
            q=s['whole']['changes'][key]
            low,high=[100*a for a in q['scene_bootstrap95']]
            c=TEAL if i==2 else INK if i==3 else BLUE
            ax.plot([low,high],[rows[i]]*2,color=c,lw=1.6)
            ax.plot(q['delta_sr']*100,rows[i],'o',ms=6.8,color=c,mec='white',mew=.75)
            text(x+.096,rows[i],f"{q['win']} / {q['loss']}",10.4,c,i>=2,'center')
        for k,tick in enumerate([-lim,0,lim]):
            text(x+.069*(k-1),.218,str(tick) if tick<=0 else '+'+str(tick),8.9,PALE,False,'center')
    line(.174)
    text(.043,.119,'Points show the change in success rate, in percentage points. Lines show 95% intervals from resampling buildings.',9.95,PALE)
    text(.043,.059,'Counts show gains and losses against the preceding policy. The last row compares the eight-count controller to the original.',9.95,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('pipeline.'+ext),dpi=220)
    fig.savefig(Y/'figures/pipeline.png',dpi=104)
    plt.close(fig)


if __name__=='__main__':
    records=observed()
    output=aggregate(records)
    folder=X/'analysis'
    table(folder/'pipeline.csv',records)
    dump(folder/'pipeline.json',output)
    draw(output)
