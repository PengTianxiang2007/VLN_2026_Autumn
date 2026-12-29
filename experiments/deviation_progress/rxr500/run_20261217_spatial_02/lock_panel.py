"""Declare all candidates and controls before accessing validation results."""
from dataclasses import asdict
from context_api import cohort,sources
from panel import PANEL,CONTROLS,PRIMARY
from base_pass import protocol
from pathlib import Path

HERE=cohort.HERE
ROOT=cohort.ROOT
LOCK=HERE/'frozen.json'


def snapshot():
    parent=sources.verify()
    assert cohort.read(HERE/'observations.json')==protocol()
    files=[HERE/name for name in ('base_pass.py','context_api.py','decisions.py','context_queries.py','cues.py',
                'native_pair.py','panel.py','policy_runtime.py','read_fronts.py','review_open.py','run_recording.py',
                'lock_panel.py','observations.json','development.csv','routes.json')]
    files+=[ROOT/'core/evo_recovery'/name for name in ('spatial.py','relations.py','navigation_bank.py')]
    files+=[cohort.PILOT/name for name in ('detector.py','extract.py','sources.py','inquiry.py',
                    'adapter.py','frozen.json')]
    return dict(primary=PRIMARY,alternatives={v:asdict(p) for v,p in PANEL.items()},
             diagnostic={v:asdict(p) for v,p in CONTROLS.items()},at_most_checks_per_episode=3,
             parent='v106',model=parent['model'],selector='siglip-so400m-patch14-384',
             temperature=parent['temperature'],seed=parent['supervisor_seed'],
             split='OpenNav-100 (both experts) development only. Earlier M3 result on D/E known. D/E are '
                   'retrospective, not validation. No individual D/E cases inspected for M6-M11 development. '
                   'F is the only reserved paired confirmation. Original F navigation and read-only common '
                   'v106 JSON extraction can overlap development. F outcomes are sealed until decisions are fixed.',
             target='Strict success alert fraction under 20% per expert on F. Also report every earlier D/E '
                    'subgroup and both experts. Never replace the named primary based on a confirmation result. '
                    'Rank the other passing candidates descriptively by failed trajectories flagged, then early flags.',
             files={str(p.relative_to(ROOT)):cohort.sha(p) for p in files})


def check():
    stored=cohort.read(LOCK)
    stored.pop('created')
    if snapshot()!=stored:raise RuntimeError('Source or candidate change after lock')
    return stored


if __name__=='__main__':
    if not LOCK.exists():cohort.once(LOCK,dict(created=cohort.now(),**snapshot()))
    print(check()['primary'],cohort.sha(LOCK))
