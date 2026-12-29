"""Build a uniform selected-arm ledger from disclosed results only. No policy reads this file."""
import argparse
import csv
from collections import defaultdict
from math import ceil
from pathlib import Path
from statistics import mean, median
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
WORK=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PROJECT=ROOT.parents[2]/'EvoRecoveryNav'
sys.path.insert(0,str(BASE))
from paired import table

STUDIES={
 '12':('报警后交还','一轮策略与配对对照','online','native'),
 '17':('进度报警','一轮策略与配对对照','online','native'),
 '29':('开发角度','复用报警前缀','final','native'),
 '40':('抵达时补历史','复用报警前缀','V','A'),
 '31b':('专家先转向','复用报警前缀','R','A'),
 '39':('指令随回退','复用报警前缀','selected','native'),
 '35':('动作反馈','训练，逐批更新','live','native'),
 '36':('动作反馈','冻结，整程执行','live','native'),
 '42':('交还历史','训练，受控回归','chosen','native'),
 '43':('交还历史','冻结，受控回归','chosen','native'),
 '44':('报警复判','训练，含探索','live','native'),
 '45':('报警复判','冻结，整程执行','live','native'),
 '51':('停止复核','冻结，整程执行','live','native'),
 '52':('交还历史','冻结，受控回归','chosen','native'),
 '53':('中间转角','冻结，受控回归','chosen','native'),
 '54':('换接 ASENA','冻结，受控回归','chosen','native'),
 '55':('实际反走后选历史','冻结，整程执行','live','native'),
 '56':('角度探索','冻结，相同命令复用','explore','native'),
 '60':('学习交还分界','冻结，复用交还轨迹','final','native'),
 '57':('首次报警后放行','冻结，遮蔽与分支复用','selected','native')}
TITLES={'first':'开发 1','second':'开发 2','transfer':'迁移','holdout':'留出','open':'OpenNav',
        'r2r':'保留 R2R','rxr':'保留 RxR','replica':'接续 63','train':'训练'}
YAW={'aligned':'对齐','side':'侧转','deg30':'转 30°','deg60':'转 60°'}
FULL=['55','36','45','51','43','52','53','54','60','35','44','42','56','57','12','17','29','40','31b','39']
EARLY=['36','35','42','44','56','57','12','17','29','40','31b','39']

def path(n):
    d,=BASE.glob('run_*_'+str(n).zfill(2)+'_*')
    return d

def files(n):
    if n=='60':return [('paired.csv','train')]+[(f'transfer{m}.csv','transfer') for m in range(52,56)]
    if n in ('39','31b'):
        return [('dev.csv',None),('eval.csv',None)]
    if n=='51':
        return [('eval.csv',None),('train_results.csv','train')]
    if n=='56':return [('paired.csv',None),('training.csv','train')]
    if n=='43':return [('choices.csv','replica')]
    if n in ('53','54'):return [('conditions.csv','replica')]
    if n=='52':return [(k+'_choices.csv',k) for k in ('r2r','rxr')]
    return [('paired.csv','train' if n in ('35','42','44') else None)]

def numeric(x,kind=float):
    return kind(x) if x not in (None,'') else None

def record(n,fp,r,part):
    label,method,arm,base=STUDIES[n]
    orient=r['state'] if n in ('43','52','53','54') else ''
    if n=='60':
        if part=='train':
            arm,method='chosen','训练，随机探索'
        else:
            part=r['group']
            orient=r['state'] if r['state']!='online' else ''
    suffix=' · '+YAW[orient] if orient else ''
    title=TITLES.get(part,part)+suffix
    training=part=='train'
    if training and n=='51':method='训练，含探索'
    if training and n=='56':arm,method='explore_live','训练，等命令复用'
    session=part+('/'+orient if orient else '')
    code=n+'/'+session
    group=code+'  '+label
    if n=='60' and not training:
        flags=['takeovers','moves','seconds']
    elif n=='56' and training:
        flags=['takeovers','moves','elapsed']
    elif n in ('29','40','31b','36','56'):
        flags=[arm+'_'+k for k in ('takeovers','moves','elapsed')]
    else:
        flags=['takeovers','moves',{'12':'takeover_seconds','17':'takeover_seconds','39':'elapsed',
                 '35':'handback_seconds','44':'handback_seconds','45':'handback_seconds',
                 '55':'handback_seconds'}.get(n,'since_takeover')]
    times,moves,elapsed=[numeric(r[k],kind) for k,kind in zip(flags,(int,int,float))]
    assert times in (0,1) and moves>=0 and moves<=500
    assert (times==1)==(elapsed is not None) and (elapsed is None or elapsed>=0)
    assert times or moves==0
    why='从接管计时'
    if n=='56' and r['source'] not in ('56','fresh'):why='复用同一命令'
    if n=='57':why='复用 36 的 V'
    if n=='60':
        why='受控纠偏' if training else '复用补跑反走' if r['time_from']=='control_return' else '复用原计时'
    if n in ('29','40','31b','39'):why='复用原前缀'
    if n in ('42','43','52','53','54'):why='受控纠偏'
    if n=='31b' and int(r[arm+'_estimated']):why='复用计时估计'
    details={k:None for k in ['steps','original_steps','expert','monitor','runtime','diag_calls','wall','intent']}
    if n in ('12','17'):
        details.update(steps=r['steps'],intent=r['choice'],wall=r['experiment_seconds'])
    if n=='29':details.update(intent=r['final_source'])
    if n in ('40','31b'):details.update(intent=r[arm+'_effective'])
    if n=='39':details.update(intent=r['choice'])
    if n in ('35','44'):
        details.update(steps=r['steps'],monitor=int(r['checks'])+int(r.get('counter_checks',0)),
                      expert=r.get('expert_calls'),runtime=r['train_seconds'],intent=r.get('choice',r['plan']))
    if n=='36':
        details.update(steps=r['live_steps'],original_steps=r['native_steps'],expert=r['online_expert_calls'],
           monitor=r['checks'],runtime=r['own_seconds'],wall=r['measured_seconds'],
           diag_calls=r['diagnostic_expert_calls'],intent=r['live_plan'])
    if n=='45':
        details.update(steps=r['steps'],original_steps=r['native_steps'],expert=r['expert_calls'],
           monitor=int(r['monitor_calls'])+int(r['counter_calls']),runtime=r['experiment_seconds'],
           wall=r['experiment_seconds'],diag_calls=0,intent=r['choice'])
    if n=='51':
        details.update(steps=r['live_steps'],original_steps=r['native_steps'],expert=r['calls'],
              monitor=0,runtime=r['system_seconds'],wall=r['measured_seconds'],
              diag_calls=r['diagnostic_calls'],intent=r['choice'])
    if n=='55':
        details.update(steps=r['steps'],original_steps=r['native_steps'],expert=r['calls'],
              monitor=r['judge_calls'],runtime=r['elapsed'],wall=r['total'],
              diag_calls=r['control_calls'],intent=r['choice'])
    if n=='56':
        details.update(steps=r['steps' if training else 'explore_steps'],
             original_steps=r.get('native_steps'),intent=r['plan' if training else 'explore_plan'])
    if n=='57':
        details.update(steps=r['selected_steps'],original_steps=r['native_steps'],
                       intent=r['selected_arm'],monitor=r['checks'])
    if n=='60':
        details.update(steps=r['steps'],runtime=r.get('elapsed'),intent=r['arm' if training else 'final_arm'])
    if n in ('42','43','52','53','54'):
        details.update(steps=r.get('steps'),runtime=r['seconds' if n=='42' else 'elapsed'],
                      intent=r['arm' if n=='42' else 'policy'])
    passed=int(r[base])
    live=int(r[arm])
    assert passed in (0,1) and live in (0,1) and int(r['seed'])==100
    x=dict(code=code,group=group,experiment=n,label=label,method=method,cohort=title,part=part,orientation=orient,
           scene=r['scene'],eid=r['eid'],seed=int(r['seed']),baseline=passed,base_spl=float(r[base+'_spl']),
           chosen=live,spl=float(r[arm+'_spl']),difference=live-passed,
           outcome={0:'同成' if live else '同败',1:'救回',-1:'损失'}[live-passed],takeovers=times,
           moves_once=moves if times else None,moves=moves,elapsed=elapsed,how=why if times else None,
           sol_full=numeric(r['sol_full']),sol_spl=numeric(r['sol_full_spl']),
           sol_moves=numeric(r['sol_full_moves']),sol_seconds=numeric(r['sol_full_seconds']),
           decision=details.pop('intent'),source=str(fp.relative_to(BASE)))
    x.update({k:numeric(v,int if k in ('steps','original_steps','expert','monitor','diag_calls') else float)
               for k,v in details.items()})
    assert 0<=x['spl']<=live+1e-6 and 0<=x['base_spl']<=passed+1e-6
    return x

def build(studies):
    cases=[]
    for n in studies:
        for name,part in files(n):
            fp=path(n)/name
            with fp.open() as f:
                for r in csv.DictReader(f):
                    cases.append(record(n,fp,r,part or r['block']))
    groups=defaultdict(list)
    for r in cases:groups[r['code']].append(r)
    summary=[]
    for key,rows in groups.items():
        assert len({(r['eid'],r['seed']) for r in rows})==len(rows),key
        case=rows[0]
        t=sorted(r['elapsed'] for r in rows if r['takeovers'])
        q={k:case[k] for k in ['code','group','experiment','label','method','cohort','source']}
        def avg(k):
            v=[r[k] for r in rows if r[k] is not None]
            return mean(v) if len(v)==len(rows) else None
        q.update(n=len(rows),buildings=len(set(r['scene'] for r in rows)),
             base_s=sum(r['baseline'] for r in rows),base_sr=avg('baseline'),base_spl=avg('base_spl'),
             success=sum(r['chosen'] for r in rows),sr=avg('chosen'),spl=avg('spl'),
             won=sum(r['difference']==1 for r in rows),lost=sum(r['difference']==-1 for r in rows),
             delta=avg('difference'),delta_spl=avg('spl')-avg('base_spl'),
             takeovers=len(t),physical=sum(r['moves']>0 for r in rows),
             total_moves=sum(r['moves'] for r in rows),total_time=sum(t),med=median(t) if t else None,
             p90=t[ceil(.9*len(t))-1] if t else None,sol_sr=avg('sol_full'),sol_spl=avg('sol_spl'),
             **{k:avg(k) for k in ('steps','original_steps','expert','monitor','runtime','diag_calls','wall')})
        assert q['success']-q['base_s']==q['won']-q['lost']
        summary.append(q)
    return cases,summary

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--final',action='store_true')
    p.add_argument('--studies',nargs='+',choices=FULL)
    args=p.parse_args()
    rows,groups=build(args.studies or (FULL if args.final else EARLY))
    WORK.mkdir(exist_ok=True,parents=True)
    if not args.studies:
        table(WORK/'takeovers.csv',rows)
        table(HERE/'costs.csv',groups)
    print(len(rows),'selected task records,',len(groups),'groups')
    for q in groups:
        if q['code'].endswith('/open'):
            print(q['code'],q['base_s'],q['success'],q['takeovers'],q['physical'],q['total_moves'],round(q['total_time'],2))
