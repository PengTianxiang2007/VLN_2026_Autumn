"""Reuse the existing Q4 scheduler, its GPU leases, launch snapshots and scoring hook."""
import runpy
import sys
from experiment import MDW, I, HERE, OUT, digest, save, load
root = OUT/sys.argv[1]
for source in (I/'launch.py', I/'worker.py', MDW/'experiment.py', MDW/'base_AJ.json',
               HERE/'candidate_MDW.json'):
    copy = root/('inherited-' + source.name)
    if not copy.exists():
        copy.write_bytes(source.read_bytes())
    assert digest(copy) == digest(source)
runpy.run_path(str(root/'inherited-launch.py'), run_name='__main__')
