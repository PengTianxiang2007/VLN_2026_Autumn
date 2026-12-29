"""Record one immutable choice before the independent recovery evaluation."""
from datetime import datetime, timezone
import hashlib
import json
import subprocess
import sys
from pairs import HERE, ROOT, read
sys.path.insert(0,str(ROOT))

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

if __name__=='__main__':
    from core.evo_recovery import m192_control
    from scripts.run_m192_recovery import parse
    assert sys.argv[1:] == [m192_control.VERSION]
    sys.argv[1:]=['--expert','streamvln','--check','--ids','1']
    a=parse()
    active=read(ROOT/'experiments/deviation_progress/current_best.json')
    src=ROOT/active['lock']
    assert active['version']=='M192' and sha(src)==active['lock_sha256']
    record=read(src)
    original={k:v for k,v in record['sources'].items() if k.startswith('core/')}
    assert all(sha(ROOT/k)==v for k,v in original.items())
    panels={t:(HERE/f'{t}.txt').read_text().split() for t in ('pilot','expand','confirm','rxr_g')}
    assert len(set(panels['pilot']+panels['expand']+panels['confirm']))==100
    assert len(set(panels['rxr_g']))==50
    code=[ROOT/k for k in original]
    code += list((ROOT/'core/evo_recovery').glob('*.py'))
    code += [ROOT/k for k in ['scripts/run_m192_recovery.py','scripts/run_evo_recovery.py',
        'core/rxr_handoff.py','backbone/asenavln/vlnverse/adapter.py','backbone/asenavln/rsi.py',
        'backbone/streamvln/streamvln/streamvln_eval_rxr.py']]
    code += [HERE/(k+'.txt') for k in panels]
    code += [HERE/k for k in ('reserve_g.py','rxr_g.json','launch.sh','pairs.py','local.py','serve.py')]
    choice=dict(frozen_utc=datetime.now(timezone.utc).isoformat(),git=subprocess.check_output(
        ['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(), detector=active['version'],
        detector_lock=active['lock_sha256'], version=m192_control.VERSION,
        budget=a.budget,seed=a.seed,max_moves=a.max_moves,max_interventions=a.max_interventions,
        model=record['model'],qwen_seed=record['qwen_seed'],serving=record['serving'],
        experts=['asenavln','streamvln'], benchmark={'pilot':'opennav100','expand':'opennav100',
          'confirm':'opennav100','rxr_g':'rxr'}, development=['pilot','expand'],
        evaluation=['confirm','rxr_g'],reuse=False, primary='paired SR and mean SPL including failures',
        sources={str(f.relative_to(ROOT)):sha(f) for f in sorted(set(code))})
    file=HERE/'recovery_lock.json'
    with file.open('x') as out:
        json.dump(choice,out,indent=2,ensure_ascii=False)
        out.write('\n')
    print(m192_control.VERSION,sha(file))
