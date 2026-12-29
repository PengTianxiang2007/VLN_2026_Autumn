"""Attach base readers to individual idle Qwen replicas. Never mix answer masks."""
import base_pass as shared
from judges import record
import sys

normal=shared.endpoint

def available(slot):
    gate=shared.OUT/f'structured-{slot}'
    if not gate.is_file() or not record(slot).is_file():return
    if gate.read_text().strip()!=shared.read(record(slot))['port']:return
    return normal(slot)

if __name__=='__main__':
    shared.endpoint=available
    shared.run(sys.argv[1])
