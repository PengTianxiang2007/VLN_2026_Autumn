"""Use the original first-alarm metadata schema for cross-panel comparisons."""
import sys
from pathlib import Path
from bind import LOCAL, now, once, read, sha
import session
import runtime

if __name__ == '__main__':
    # Keep the previous serialized fields. The progress counter is still used
    # by the monitor, and is exposed in full by session.py replay.
    meta = LOCAL / 'format.json'
    if not meta.exists():
        assert not (LOCAL/'predictions.json').exists()
        once(meta, dict(when=now(), adapter=sha(Path(__file__)), rules=sha(LOCAL/'frozen.json'),
                        change='Serialize first_signals using the original E schema.'))
    assert read(meta)['adapter'] == sha(Path(__file__)) and read(meta)['rules']==sha(LOCAL/'frozen.json')
    assert sys.argv[1] in ('D', 'predict', 'score', 'dev')
    session.ev.evidence_at = runtime.parent.evidence_at
    session.run(sys.argv[1])
