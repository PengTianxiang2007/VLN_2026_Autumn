import json
import os
import time
from pathlib import Path


_stream = None


def record(stage, start, **fields):
    global _stream
    end = time.perf_counter()
    row = dict(end_unix=time.time(), duration_s=end-start, stage=stage, **fields)
    if _stream is None:
        file = Path(os.environ['SPOTTER_TIMING_DIR']) / f'timing-{os.getpid()}.jsonl'
        _stream = file.open('a', buffering=1)
    _stream.write(json.dumps(row) + '\n')
