"""Record the rule before training and the final two actions before unblinding 36."""
import sys
from locked import HERE, ROOT, STATIC, TRAIN, MANIFEST, bank, train, digest, hash_json, read, pooled
from scripts.evo_workers import utc
from scripts.evo_episodes import once

def main(option):
    assert option in ('design','final')
    assert not (STATIC/'summary.json').exists(), 'Pre-unblinding stamp required'
    sources = [ROOT/'scripts/evo_reconsider.py',ROOT/'tests/test_evo_reconsider.py']
    sources.extend(sorted((ROOT/'core/evo_reconsider').glob('*.py')))
    for directory in (TRAIN,HERE):
        sources.extend(sorted(directory.glob('*.py')))
        sources.append(directory/'start.sh')
    hashes = {str(p.relative_to(ROOT)):digest(p) for p in sources}
    locked = HERE/'design.json'
    if option=='design' and not locked.exists():
        assert not train.checkpoint(0).exists()
        once(locked,dict(utc=utc(),source=hashes,train=train.PART,validation=MANIFEST))
    doc=read(locked)
    assert doc['source']==hashes and doc['train']==train.PART and doc['validation']==MANIFEST
    print(doc['utc'],digest(locked))
    if option=='final':
        policy=bank(audit=True)
        record=HERE/'decision.json'
        when=read(record)['utc'] if record.exists() else utc()
        once(record,dict(utc=when,design=digest(locked),seal=digest(train.checkpoint(train.K)),
             policy=hash_json(policy),decisions=train.decisions(policy),pooled=pooled(policy)))
        print(read(record))

if __name__=='__main__':main(sys.argv[1])
