"""Score one locked development/validation panel, accounting for deployable probes only."""
from freeze import check
from sources import DATA,HERE,DEST,fronts,source,expert,read
from analysis_io import load,labels,save,score
from detector import PANEL,PRIMARY,detect,can_change
from evaluate_profiles import Archive
from statistics import mean
from collections import defaultdict,Counter
import argparse,json

MODES={'v106':'full','local':'local','off':'off'}
EXPERTS=['asena','streamvln','both']


def metered(group,k,c,mode,profile):
    root=DATA[group]
    blob=source(group,k)
    extra=blob['extra'].copy()
    if mode=='off':extra['repeat']=[]
    elif mode=='local':extra['repeat']=[dict(r,revisit=255,anchor=None) for r in extra['repeat']]
    # Archive uses the original OUT path. Supply the right location only to
    # this in-memory evaluator, never mutate the archived source or callbacks.
    import evaluate_profiles
    old=evaluate_profiles.OUT
    try:
        evaluate_profiles.OUT=root
        archive=Archive(k,['json_pass','binary','stage'])
        return archive.run(c,blob['windows'],extra,profile)
    finally:evaluate_profiles.OUT=old


def run(group):
    lock=check()
    sources=dict(fronts(group))
    full=load(group,None,'full')
    modes={'full':full,'local':load(group,None,'local'),'off':load(group,None,'off')}
    arms={arm:load(group,arm) for arm in ['spatial','uniform']}
    changed=read(DEST/'ablate'/(group+'.json'))
    cases=[]
    for k,c in sources.items():
        original=next((r for r in full[k] if r['alarm']),None)
        for version in [*MODES,*PANEL]:
            p=PANEL.get(version)
            mode=MODES.get(version,'local')
            seq=arms[p.prompt][k] if p and p.prompt else modes[mode][k]
            moves=0
            cost=0.
            rows=[]
            for r in seq:
                if not p:
                    rows.append(dict(alarm=r['alarm'],wide=r['wide'],reason=version))
                    continue
                if can_change(r,p):
                    assert r['extra'] is not None
                    moves+=1
                    cost+=r['cost']
                    d=detect(r,p)
                else:
                    d=detect(dict(r,extra=None),p)
                    assert d['alarm']==detect(r,p)['alarm']
                rows.append(d)
            assert moves<=2
            first=next(((r,d) for r,d in zip(seq,rows) if d['alarm']),None)
            f,reason=first if first else (None,None)
            cases.append(dict(version=version,group=group,mode=mode,key=k,expert=expert(k),
                parent=original['t'] if original else None,parent_early=int(bool(original and not original['stop'])),
                first=f['t'] if f else None,alarm=int(bool(f)),early=int(bool(f and not f['stop'])),
                wide=int(any(d['wide'] for d in rows)),wide_early=int(any(d['wide'] and not r['stop'] for r,d in zip(seq,rows))),
                reason=reason['reason'] if reason else '',extra=moves,seconds=round(cost,4)))
    # No labels are joined until the complete decision table for this group exists.
    truth=labels(group)
    assert set(truth)==set(sources)
    recalculated={}
    for item in cases:
        k,mode=item['key'],item['mode']
        ref=truth[k]
        assert item['parent']==(int(ref['first']) if ref['first'] else None)
        assert item['parent_early']==int(ref['early'])
        if mode in changed.get(k,{}):
            if (k,mode) not in recalculated:
                recalculated[k,mode]=metered(group,k,sources[k],mode,lock['parent'][expert(k)])
            cost=recalculated[k,mode]
        else:cost=ref
        item.update(success=int(ref['success']),scene=ref['scene'],episode=ref['episode'],spl=float(ref['spl']),
                    requests=int(cost['requests'])+item['extra'],
                    service_s=round(float(cost['service_s'])+item['seconds'],4))
    return cases


def summarize(cases):
    def pct(a,n):return round(a/n*100,2) if n else ''
    rows=[]
    for group in ('open','D','E','DE'):
        for version in [*MODES,*PANEL]:
            group_v=[r for r in cases if (r['group'] in ('D','E') if group=='DE' else r['group']==group)
                     and r['version']==version]
            for expert in EXPERTS:
                s=[r for r in group_v if expert=='both' or r['expert']==expert]
                if not s:continue
                z=score(s)
                good,bad=z['success'],z['fail']
                paired=Counter((r['success'],r['alarm']) for r in s if (r['parent'] is not None)!=r['alarm'])
                rows.append(dict(group=group,version=version,expert=expert,**z,
                    sr_pct=pct(good,len(s)),recall_pct=pct(z['hit'],bad),alert_pct=pct(z['alert'],good),
                    early_hit_pct=pct(z['early_hit'],bad),early_alert_pct=pct(z['early_alert'],good),
                    wide_hit_pct=pct(z['wide_hit'],bad),wide_alert_pct=pct(z['wide_alert'],good),
                    wide_early_hit=sum(r['wide_early'] for r in s if not r['success']),
                    wide_early_alert=sum(r['wide_early'] for r in s if r['success']),
                    gained=paired[0,1],lost=paired[0,0],added_alert=paired[1,1],removed_alert=paired[1,0],
                    avg_request=round(mean(r['requests'] for r in s),4),
                    avg_service=round(mean(r['service_s'] for r in s),3)))
    return rows

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('groups',nargs='*',default=list(DATA))
    groups=cli.parse_args().groups
    cases=[]
    for group in groups:
        cases.extend(run(group))
        print('scored',group,flush=True)
    table=summarize(cases)
    for r in table:
        if r['expert']=='both' or r['version'] in (PRIMARY,'v106'):
            print(*(r[v] for v in ('group','version','expert','hit','fail','alert','success',
                   'early_hit','early_alert','extra','avg_request','avg_service')))
    folder=HERE if groups==list(DATA) else DEST
    save(folder/'cases.csv',cases)
    save(folder/'metrics.csv',table)
