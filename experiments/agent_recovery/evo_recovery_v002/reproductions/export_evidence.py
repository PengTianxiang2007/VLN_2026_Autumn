"""Export a small local audit pack from completed, already reported paired experiments."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
KIT=ROOT.parents[2]/'EvoRecoveryNav/audit'
sys.path.insert(0,str(KIT))
sys.path.insert(0,str(BASE/'analysis'))
from connectivity import connected as reachable
import verify

manifest=[]
cases=[]
spec={}


def records(source):
    with source.open() as f:data=list(csv.DictReader(f))
    manifest.append(dict(source=str(source.relative_to(BASE)),rows=len(data),sha256=verify.digest(source)))
    return data


def load(n,fn='paired.csv'):
    directory,=BASE.glob('run_*_'+str(n).zfill(2)+'_*')
    return records(directory/fn)


def test(label,weights,family=''):
    return dict(label=label,weights=weights,family=family)


def pair(a,b,family=''):
    return test(a+' minus '+b,{a:1,b:-1},family)


def include(group,rows,columns,comparisons,expected):
    verify.check(group not in spec and len(rows)==expected,group,'size',len(rows),'expected',expected)
    verify.check(len(set((r['eid'],r['seed']) for r in rows))==expected,group,'duplicated task')
    if not isinstance(columns,dict):
        columns={a:a for a in columns}
    spec[group]=dict(n=len(rows),conditions=list(columns),contrasts=comparisons)
    for r in rows:
        for name,k in columns.items():
            y=float(r[k])
            verify.check(y in (0,1),group,name,'not binary')
            cases.append(dict(group=group,eid=r['eid'],seed=r['seed'],scene=r['scene'],
                              condition=name,success=int(y),spl=r[k+'_spl']))


def yaw(group,data,n,family='',states=('aligned','side')):
    columns=['native']+[st+'_'+arm for st in states for arm in ('original','history','repeat')]
    u,v=states
    comparisons=[]
    for a,b in [('history','original'),('history','repeat'),('repeat','original')]:
        comparisons.append(test(a+'/'+b+' by yaw',
                     {u+'_'+a:1,u+'_'+b:-1,v+'_'+a:-1,v+'_'+b:1},
                     family if b=='original' and a=='history' else ''))
    include(group,data,columns,comparisons,n)


def tagged(rows,key,value):
    return [r for r in rows if r[key]==value]


def previous():
    source=records(BASE/'history.csv')
    full={}
    initial=[]
    for r in source:
        eid=r['eid']
        item=full.setdefault(eid,{k:r[k] for k in ('eid','seed','scene','base','base_spl')})
        arm=r['name']
        verify.check(arm not in item and all(item[k]==r[k] for k in ('seed','scene','base','base_spl')),
                     eid,arm,'historical identity')
        item.update({arm:r['success'],arm+'_spl':r['spl']})
        if arm=='G0':
            initial.append(item)
    for q in full.values():
        verify.check(all(q['R2'+k]==q['base'+k] for k in ('','_spl')),'R2 identity',q['eid'])
    include('v001/full',list(full.values()),['R2','R3','V2','Direct','T2'],
            [pair(k,'R2') for k in ['R3','V2','Direct','T2']],100)
    include('v001/initial',initial,['R2','G0'],[pair('G0','R2')],49)
    handoff=load(1)
    for r in handoff:
        ref=full[r['eid']]
        verify.check(r['scene']==ref['scene'] and r['native']==ref['R2'] and
                     float(r['native_spl'])==float(ref['R2_spl']),'historical parent',r['eid'])
        r['seed']=ref['seed']
    for key,size in [('direct',45),('v2',29)]:
        include('01/'+key,tagged(handoff,'src',key),['native','original','stale','residual'],
            [pair('residual','original'),pair('residual','stale')],size)


def four():
    rows=load(4)
    cols=['native']+[a+'_'+b for a in ('early','late') for b in ('early','late','original')]
    include('04/positions',rows,cols,[test('matched minus swapped',
            {'early_early':.5,'late_late':.5,'early_late':-.5,'late_early':-.5})],109)


def study_early():
    four()
    rows=load(13)
    for part in ('new','open'):
        yaw('13/'+part,tagged(rows,'src',part),41)
    yaw('41/asena',load(41),22)
    rows=load(26,'evaluation.csv')
    cols=['native','full','cut','selected','fixed','warm_full','warm_cut','warm_selected']
    include('26/continuation',tagged(rows,'eligible','1'),cols,
            [pair('selected','full','26-primary'),pair('selected','fixed','26-primary'),
             pair('warm_full','full'),pair('cut','full')],63)
    include('26/all',rows,cols,[pair('warm_full','full'),pair('selected','full','26-all'),
            pair('selected','fixed','26-all')],200)
    rows=load(29)
    for part in ('open','transfer'):
        include('29/'+part,tagged(rows,'block',part),['native','clear','initial','ninety','arrival','final'],
                [pair('final',a,'29-'+part) for a in ('native','initial','ninety','arrival')],100)
    rows=load(40)
    for part in ('open','transfer'):
        include('40/'+part,tagged(rows,'block',part),['A','D','P','H','B','V'],
                [pair('B','P'),pair('V','H'),pair('B','A')],100)
    stopping('initial')


def stopping(stage):
    rows=load(49,stage+'_paired.csv')
    for study,title,go,near in ([('3','open',41,19),('9','asena',22,12),('26','suffix',63,43)]
                                 if stage=='initial' else [('37','replica',63,43)]):
        g=tagged(rows,'study',study)
        arms=[a for a in ['native','cold','history','prefix','repeat','reverse','foreign','cut','history_cut'] if g[0].get(a)]
        trials=[pair(a,b) for a,b in [('history','cold'),('history','repeat'),('prefix','repeat')] if a in arms and b in arms]
        for x,key,n in [('1','near',near),('0','far',go)]:
            include('49/'+title+'/'+key,tagged(g,'near',x),arms,trials,n)


def bridge():
    data=load(17)
    arms=['native','online','static','clear','warm_now','retrace','history','fixed','terminal','local']
    for block in ('open','transfer','holdout'):
        rr=tagged(data,'block',block)
        include('17/'+block,rr,arms,
                [pair('online','native'),pair('online','fixed')],100)
    transfer=[r for r in data if r['block'] in ('transfer','holdout')]
    include('17/paired_transfer',transfer,arms,
            [pair('online',b,'17-primary') for b in ('native','static','fixed')],200)
    alerts=load(26,'alerts.csv')
    for stage,n in [('open',100),('paired_transfer',200)]:
        trials=load(18,stage+'.csv')
        include('18/'+stage,trials,['native','cold','warm','local','terminal','best','paired_policy'],
                [pair('local',b,'18-'+stage) for b in ('cold','best')]+
                [pair('local','native'),pair('local','terminal')],n)
        subset=[q for q in alerts if (q['component']=='open')==(stage=='open')]
        include('26/alerts/'+stage,subset,['native','full','cut','selected','fixed'],
                [pair('selected',b,'26-'+stage) for b in ('full','fixed')],n)


def alarms():
    rows=load(12)
    arms=['native','online','clear','retrace','history','fixed','terminal','local']
    for stage in ['open','transfer']:
        include('12/'+stage,tagged(rows,'block',stage),arms,
                [pair('online',b) for b in ('native','clear','fixed')],100)
    source=BASE/'analysis/detector_pairs.csv'
    with source.open() as f:joined=list(csv.DictReader(f))
    manifest.append(dict(source=str(source.relative_to(BASE)),rows=len(joined),sha256=verify.digest(source)))
    verify.check(all(q['matches']=='1' and q['moon_native']==q['mia_native']
                     and abs(float(q['moon_native_spl'])-float(q['mia_native_spl']))<1e-6
                     for q in joined),'unaligned alarms')
    include('12+17/alarms',joined,dict(native='moon_native',moon='moon',mia='mia'),
            [pair('mia','moon'),pair('moon','native'),pair('mia','native')],297)
    feasible=tagged(load(40),'possible','1')
    returned=[r for r in feasible if r['stationary']==r['alternative']=='1']
    for title,x,n in [('feasible',feasible,79),('returned',returned,47)]:
        include('40/'+title,x,['A','D','P','H','B','V'],[pair('B','P'),pair('V','H')],n)


def initial_positions():
    cols=['native']+[s+'_'+a for s in ('off','heading','restored') for a in ('original','prefix','repeat')]
    include('10b/positions',tagged(load('10b'),'moving','1'),cols,
            [test(s+' minus off',{s+'_prefix':1,s+'_original':-1,'off_prefix':-1,'off_original':1})
             for s in ('heading','restored')],41)


def history_and_text():
    arms=['A','D','W','T','B','V','R']
    rows=load('31b','eval.csv')
    for block in ('open','transfer'):
        g=tagged(rows,'block',block)
        name='31b/'+block
        include(name,g,arms,[pair('R',b,name+'-task') for b in ('A','D','T')],100)
        valid=tagged(g,'feasible','1')
        if valid:
            include(name+'/feasible',valid,arms,[pair('R','V',name+'-local'),
                    pair('T','W',name+'-local')],len(valid))
    rows=load(39,'eval.csv')
    for block in ('open','paired_transfer'):
        g=[r for r in rows if r['block'] in (('open',) if block=='open' else ('transfer','holdout'))]
        name='39/'+block
        arms=['native','S','T','F','selected']
        include(name,g,arms,[pair('selected',b,name+'-task') for b in ('native','S')],
                100 if block=='open' else 200)
        diff=tagged(g,'cell','different')
        if diff:
            include(name+'/different',diff,arms,[pair('S',b,name+'-mechanism') for b in ('T','F')],len(diff))


def other_positions():
    rows=[r for r in load(37) if float(r['goal'])>=3.]
    columns=['native']+[st+'_'+arm for st in ('off','heading','restored') for arm in ('original','prefix','repeat')]
    comp=[test(k+' minus off', {k+'_prefix':1,k+'_original':-1,'off_prefix':-1,'off_original':1},
               '37-primary') for k in ('heading','restored')]
    comp.extend(test(k+' '+a+' minus '+b+' change',
                     {k+'_'+a:1,k+'_'+b:-1,'off_'+a:-1,'off_'+b:1},'37-components')
                for k in ('heading','restored') for a,b in [('repeat','original'),('prefix','repeat')])
    include('37/positions',rows,columns,comp,63)
    stopping('followup')
    selected=records(BASE/'analysis/cutoff_comparison.csv')
    for v,k,n in [('1','near',43),('0','far',63)]:
        include('37/cutoff/'+k,tagged(selected,'near',v),['current','repeat','earlier','later'],
                [pair('earlier','later')],n)


def language():
    rows=load(38)
    cols=['native']+[p+'_'+h+'_'+a for p in ('early','late') for h in ('prefix','original') for a in ('early','late','full')]
    comparisons=[test(h+' matched minus swapped',
            {'early_'+h+'_early':.5,'late_'+h+'_late':.5,'early_'+h+'_late':-.5,'late_'+h+'_early':-.5})
                 for h in ('prefix','original')]
    comparisons.append(test('difference in matching effects',
            {a:w*sgn for c,sgn in zip(comparisons,(1,-1)) for a,w in c['weights'].items()}))
    comparisons.extend(test('late versus early with '+cmd,
        {'late_prefix_'+cmd:1,'late_original_'+cmd:-1,'early_prefix_'+cmd:-1,'early_original_'+cmd:1},
        '38-posthoc-position') for cmd in ('full','early','late'))
    include('38/returns',rows,cols,comparisons,86)


def origin_control():
    rows=load(62)
    for flag,group,n in [('1','near',43),('0','far',63)]:
        data=tagged(rows,'near',flag)
        earlier={(r['eid'],r['condition']):r for r in cases if r['group']=='49/replica/'+group}
        for v in data:
            for k,ref in [('native','native'),('C','cold'),('H','prefix'),('R','repeat')]:
                prior=earlier[v['eid'],ref]
                verify.check(v['seed']==prior['seed'] and v['scene']==prior['scene'] and
                    int(v[k])==prior['success'] and float(v[k+'_spl'])==float(prior['spl']),
                    'history origin source',v['eid'],ref)
        tests=[pair(a,b,'62-near' if group=='near' else '') for a,b in ('HF','HS','SX','XR')]
        tests.append(test('Origin by number of images',dict(H=1,F=-1,S=-1,X=1)))
        include('62/'+group,data,['native',*'CHSFXR'],tests,n)


def position_control():
    rows=load(58)
    by={r['eid']:r for r in cases if r['group']=='38/returns' and r['condition']=='native'}
    scores={(r['eid'],r['condition']):r for r in cases if r['group']=='38/returns'}
    for r in rows:
        e=r['eid']
        verify.check(r['seed']==by[e]['seed'] and r['scene']==by[e]['scene'],'position identity',e)
        for k in ['native','early_C','early_H','late_C','late_H']:
            cond=k.replace('_C','_original_full').replace('_H','_prefix_full')
            ref=scores[e,cond]
            verify.check(int(r[k])==ref['success'] and float(r[k+'_spl'])==float(ref['spl']),
                         'endpoint differs from 38',e,k)
    columns=['native']+[p+'_'+a for p in ('early','late') for a in ('C','R','H')]
    comparisons=[test('change in '+a+' minus '+b,{'late_'+a:1,'late_'+b:-1,'early_'+a:-1,'early_'+b:1})
                 for a,b in ('HR','RC')]
    include('58/position',rows,columns,comparisons,86)


def frozen(n,comparators):
    data=load(n)
    for stage in ('r2r','open','rxr'):
        family=str(n)+'-'+stage
        subset=tagged(data,'block',stage)
        include(str(n)+'/'+stage,subset,['live','native','clear','arrival']+
                (['initial','ninety'] if n==36 else []),[pair('live',m,family) for m in comparators],100)
        if n==45:
            verify.check(all(r['matched'] in ('0','1') for r in subset),'invalid match flag')
            exact=tagged(subset,'matched','1')
            if exact:
                include('45/'+stage+'/strict',exact,['live','native','clear','arrival','manual','pooled'],
                        [pair('live',m,family+'-strict') for m in comparators]+
                        [pair('live','manual'),pair('live','pooled')],len(exact))


def interface(stage=''):
    n=52 if stage else 43
    key=str(n)+'/'+stage if stage else '43'
    prefix=stage+'_' if stage else ''
    data=load(n,prefix+'paired.csv')
    if stage and not data:
        return
    size=len(data) if stage else 63
    yaw(key+'/replica',data,size,'52-mechanism' if stage else '')
    rows=load(n,prefix+'choices.csv')
    group_choices(key,data,rows,str(n)+'-interface')


def group_choices(key,data,rows,family,states=('aligned','side')):
    size=len(data)
    arms=['original','history','repeat','chosen','fixed_rule','pooled']
    cols=['native']+[v+'_'+k for v in states for k in arms]
    by={}
    ref={r['eid']:r for r in data}
    see=set()
    verify.check(len(rows)==2*size and len(ref)==size,key,'orientation counts')
    for r in rows:
        ident=(r['eid'],r['seed'],r['state'])
        verify.check(ident not in see and r['state'] in states,key,'invalid orientation',ident)
        see.add(ident)
        q=ref[r['eid']]
        verify.check(all(r[k]==q[k] for k in ('seed','scene','native','native_spl')),key,'identity',ident)
        item=by.setdefault(r['eid'],{k:r[k] for k in ('eid','seed','scene','native','native_spl')})
        for k in arms:
            actual=r[k+'_arm']
            verify.check(actual in arms[:3] and (k not in arms[:3] or k==actual),key,'arm',k,ident)
            for end in ('','_spl'):
                verify.check(float(r[k+end])==float(q[r['state']+'_'+actual+end]),key,'selection',k,ident)
                item[r['state']+'_'+k+end]=r[k+end]
    verify.check(set(by)==set(ref),key,'unmatched ids')
    u,v=states
    tests=[test('chosen minus '+b,{u+'_chosen':.5,v+'_chosen':.5,
          u+'_'+b:-.5,v+'_'+b:-.5},family if b in arms[:3] else '') for b in arms if b!='chosen']
    include(key+'/choice',list(by.values()),cols,tests,size)


def more_handbacks():
    for n in (53,54):
        data=load(n)
        rows=load(n,'conditions.csv')
        subsets=[('middle',('deg30','deg60'))]
        if n==54:subsets.append(('ends',('aligned','side')))
        verify.check(len(rows)==126*len(subsets),'incomplete handoff set',n)
        for tag,states in subsets:
            k=str(n)+'/'+tag
            yaw(k+'/replica',data,63,states=states)
            group_choices(k,data,[v for v in rows if v['state'] in states],k+'-selection',states)
    data=load(55)
    for stage in ('open','r2r','rxr'):
        k='55/'+stage
        subset=tagged(data,'block',stage)
        refs=['native','original','history','repeat','manual']
        include(k,subset,['live','clear','ninety','pooled']+refs,
                [pair('live',a,k) for a in refs]+[pair('live',b) for b in ('clear','ninety','pooled')],100)
        selected=[r for r in tagged(subset,'eligible','1') if reachable(r)]
        if selected:
            include(k+'/returned',selected,['live','original','history','repeat','manual','pooled'],
                    [pair('live',a) for a in refs[1:]],len(selected))


def exploration():
    abstain=load(57)
    for stage in ('r2r','open','rxr'):
        include('57/'+stage,tagged(abstain,'block',stage),
                ['native','always','manual','pooled','selected'],
                [pair('selected',a,'57-'+stage) for a in ('native','always')]+
                [pair('selected',a) for a in ('manual','pooled')],100)
    data=load(56)
    for stage in ('r2r','open','rxr'):
        include('56/'+stage,tagged(data,'block',stage),
                ['native','live','initial','ninety','arrival','clear','explore'],
                [pair('explore',a) for a in ('live','native','ninety')],100)
    data=records(BASE/'analysis/calibration_evaluate.csv')
    for stage in ('r2r','open','rxr'):
        include('36/calibration/'+stage,tagged(data,'block',stage),['native','live','admitted_score'],
                [pair('admitted_score',a) for a in ('native','live')],100)


def retries():
    for block in ('open','r2r'):
        for k in (1,2):
            data=load(46,block+'_retry'+str(k)+'.csv')
            cols=['original','pass0','live','frozen','initial','ninety','arrival','ninety_arrival','arrival_ninety','native','clear']
            tests=[pair('live',a,'46-pair' if k==2 and a=='frozen' else '') for a in cols[3:]]
            include('46/'+block+'/retry'+str(k),data,cols,tests,100)
            # The same binary endpoints with total travel to the first success as the SPL denominator.
            cost=cols[1:]
            charged=[dict(r,**{a+'_spl':r[a+'_cost_spl'] for a in cost}) for r in data]
            include('46/'+block+'/cost'+str(k),charged,cost,[],100)


def first_block(phase):
    data=load(48,phase+'_paired.csv')
    groups=[('open',41),('new',41)] if phase=='initial' else [('followup',63)]
    for g,n in groups:
        fields=['native']+[v+'_'+k for v in ('aligned','side') for k in ('CC','HH','RR','HC','CH','HR','RH')]
        tests=[]
        for b in ('C','R'):
            for fixed in ('memory','block'):
                head=b+'H' if fixed=='memory' else 'H'+b
                tail='H'+b if fixed=='memory' else b+'H'
                pattern={head:.5,b+b:-.5,'HH':.5,tail:-.5}
                weights={v+'_'+k:w*sign for k,w in pattern.items() for v,sign in [('aligned',1),('side',-1)]}
                family='48-L-'+g if fixed=='block' else ''
                tests.append(test('fixed '+fixed+' vs '+b,weights,family))
        include('48/'+g,data if phase=='followup' else tagged(data,'src',g),fields,tests,n)


def natural_windows():
    data=load(50)
    fields=['native']+[v+'_'+k for v in ('arrival','restore') for k in ('C','B','R','T','H')]
    for name,rows,n in [('feasible',data,79),('returned',tagged(data,'eligible','1'),47)]:
        tests=[]
        for b in ('R','T','H','C'):
            weights={v+'_'+k:w for v in ('arrival','restore') for k,w in [('B',.5),(b,-.5)]}
            tests.append(test('B minus '+b,weights,'50-'+name if b!='C' else ''))
        include('50/'+name,rows,fields,tests,n)


def stop_check():
    data=load(51,'eval.csv')
    for stage in ('r2r','open','rxr'):
        fields=['native','live','always_new','if_queued','pooled']
        tests=[pair('live',b,'51-'+stage if b in ('native','always_new') else '')
               for b in fields if b!='live']
        include('51/'+stage,tagged(data,'block',stage),fields,tests,100)


def connected(final):
    src=BASE/'rxr_metrics'
    endpoints=records(src/'endpoints.csv')
    verify.check(len(endpoints)==100 and sum(int(r['connected']) for r in endpoints)==95,'endpoint count')
    for study in ('36','45','51','55','56','57','calibration'):
        if not final and study in ('45','51','55'):continue
        group=('36/calibration' if study=='calibration' else study)+'/rxr'
        info=spec[group]
        data=records(src/(study+'.csv'))
        incoming={r['eid']:r for r in endpoints}
        for r in data:
            verify.check(all(r[k]==incoming[r['eid']][k] for k in ('scene','connected')),study,r['eid'],'mesh')
        checks=[dict(c,family=(c['family']+'-connected' if c['family'] else '')) for c in info['contrasts']]
        include(group+'/connected',tagged(data,'connected','1'),info['conditions'],checks,95)


def adaptation():
    data=load(59)
    fields=['native','frozen','greedy','fixed_probe','accumulate','once','refresh','scratch']
    for stage in ('r2r','open','rxr'):
        # Decisions depend on earlier buildings. No post-hoc independent sign flips.
        include('59/'+stage,tagged(data,'block',stage),fields,[],100)


def boundary():
    include('60/train',load(60),['native','chosen'],[],234)
    methods=('first','pool','manual','final')
    units={'52/r2r':39,'52/rxr':48,'53/middle':63,'54/ends':63,'54/middle':63,
           '55/open':100,'55/r2r':100,'55/rxr':100}
    for n in range(52,56):
        rows=load(60,'transfer'+str(n)+'.csv')
        for name in sorted({r['group'] for r in rows}):
            endpoints={}
            parts=tagged(rows,'group',name)
            states=sorted({q['state'] for q in parts})
            verify.check(len(parts)==units[name]*len(states),name,'size')
            for r in parts:
                item=endpoints.setdefault(r['eid'],{k:r[k] for k in ('eid','seed','scene','native','native_spl')})
                verify.check(all(r[k]==item[k] for k in ('seed','scene','native','native_spl')),name,'identity')
                prefix='' if n==55 else r['state']+'_'
                for label in methods:
                    verify.check(prefix+label not in item,name,'duplicate state')
                    for suffix in ('','_spl'):item[prefix+label+suffix]=r[label+suffix]
            columns=['native']+[('' if n==55 else s+'_')+a for s in states for a in methods]
            tests=[]
            if n==52:
                tests.append(test('final minus manual',{s+'_'+label:v for s in states
                      for label,v in [('final',.5),('manual',-.5)]},'60-boundary'))
            include('60/'+name,list(endpoints.values()),columns,tests,units.pop(name))
    verify.check(not units,'missing boundary groups')


def build(final):
    previous()
    study_early()
    bridge()
    alarms()
    initial_positions()
    history_and_text()
    other_positions()
    include('35/train',load(35),['native','live'],[],1536)
    include('56/train',load(56,'training.csv'),['native','prior','explore_live'],[],1536)
    include('35/calibration',records(BASE/'analysis/calibration_fit.csv'),['native','live','admitted_score'],[],1152)
    language()
    for n,arm,total in [(42,'chosen',239),(44,'live',1536)]:
        include(str(n)+'/train',load(n),['native',arm],[],total)
    first_block('initial')
    frozen(36,['native','initial','ninety','arrival'])
    exploration()
    if final:
        position_control()
        interface()
        for stage in ('r2r','rxr'):
            interface(stage)
        include('51/train',load(51,'train_results.csv'),['native','live'],[],380)
        frozen(45,['native','clear','arrival'])
        retries()
        first_block('followup')
        natural_windows()
        stop_check()
        more_handbacks()
        adaptation()
        boundary()
        origin_control()
    connected(final)
    with tempfile.TemporaryDirectory(prefix='evo-scores-') as tmp:
        d=Path(tmp)
        (d/'sources.csv').write_text(verify.as_csv(manifest))
        (d/'cases.csv').write_text(verify.as_csv(cases))
        (d/'spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=1)+'\n')
        estimates,effects=verify.compute(d)
        (d/'scores.csv').write_text(verify.as_csv(estimates))
        (d/'effects.csv').write_text(verify.as_csv(effects))
        for source in d.iterdir():
            (KIT/source.name).write_bytes(source.read_bytes())
    (KIT/'SHA256SUMS').write_text(''.join(verify.digest(KIT/v)+'  '+v+'\n' for v in verify.FILES))
    print('Exported',len(spec),'sets',len(cases),'endpoints')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--final',action='store_true')
    build(p.parse_args().final)
