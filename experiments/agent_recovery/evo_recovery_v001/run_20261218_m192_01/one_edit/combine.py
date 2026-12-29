"""Combine disjoint observed changes only. Use no outcomes for decisions."""
from pathlib import Path
import csv,statistics,shutil
HERE=Path(__file__).resolve().parent
def data(name):
    with (HERE/name).open() as f:
        return {(r['expert'],r['episode'],r['seed']):r for r in csv.DictReader(f)}
a,b=data('H13_replay.csv'),data('H14_replay.csv')
assert a.keys()==b.keys() and len(a)==100
for k,r in b.items():
    baseline=a[k]
    deferred=baseline['guard']=='defer'
    replaced=r['H14_source']=='H11'
    assert not (replaced and deferred)
    assert baseline['after']==r['h9'] and baseline['before']==r['base']
    v='base' if deferred else r['H14_source']
    r.update(H13=baseline['H13'],H13_spl=baseline['H13_spl'],H15_source=v,H15=r[v],H15_spl=r[v+'_spl'],
             H15_takeovers=0 if deferred else 1 if replaced else baseline['interventions'],
             H15_external_steps=0 if deferred or replaced else baseline['external'],
             H15_steps=baseline['baseline_steps'] if deferred else r['H11_steps'] if replaced else baseline['steps'],
             H15_post_takeover_s='' if deferred else r['H11_handoff_to_score_s'] if replaced else baseline['first_control_to_score_s'],
             H15_time_source='no_intervention' if deferred or (not replaced and baseline['interventions']=='0') else
             'one_shot_branch_excludes_monitor' if replaced else 'H9_online',
             H9_takeovers=baseline['interventions'],H9_post_takeover_s=baseline['first_control_to_score_s'],
             Sol_full='NA')
for expert in ['asenavln','streamvln','all']:
    rows=[r for r in b.values() if expert in ('all',r['expert'])]
    for v in ('base','h9','H11','H12','H13','H14','H15'):
        print(expert,v,sum(int(r[v]) for r in rows),len(rows),round(statistics.mean(float(r[v+'_spl'])for r in rows),6),
            sum(int(r[v])>int(r['base'])for r in rows),sum(int(r[v])<int(r['base'])for r in rows))
print('steps',statistics.mean(int(r['H15_steps'])for r in b.values()),'takeovers',sum(int(r['H15_takeovers'])for r in b.values()))
dest=HERE/'M192_recovery_development.csv'
with dest.open('x') as f:
    w=csv.DictWriter(f,fieldnames=list(next(iter(b.values()))));w.writeheader();w.writerows(b.values())
shutil.copy(dest,'/mnt/data/')
