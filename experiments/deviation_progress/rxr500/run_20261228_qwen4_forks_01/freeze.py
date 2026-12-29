"""Lock one development candidate and the exact two system messages before validation."""
import sys
from experiment import HERE, OUT, G, digest, edit, fingerprint, load, replay, utc

phase, arm = sys.argv[1:]
assert phase.startswith('dev') and arm in load(HERE/phase/'summary.json')
assert load(OUT/phase/'status.json')['phase']=='complete'
assert not (HERE/'candidate.json').exists() and not (OUT/'validation').exists()
import json
candidate = dict(frozen=utc(), variant=arm, phase=phase, text_sha256=fingerprint(arm),
                 split_sha256=digest(HERE/'split.json'), baseline_sha256=digest(G/'provisional_fixed10.json'),
                 dev_sha256=digest(HERE/phase/'summary.json'),
                 systems={k:edit(v,k,arm) for k,v in [('initial',replay.structured.SYSTEM),
                                                     ('segment',replay.interval.SEGMENT)]})
(HERE/'candidate.json').write_text(json.dumps(candidate,ensure_ascii=False,indent=2)+'\n')
