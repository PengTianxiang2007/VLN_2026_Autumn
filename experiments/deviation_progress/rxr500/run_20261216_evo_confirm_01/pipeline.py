"""Bind the tested harness to a distinct sample, code snapshot and output folder."""
import runpy
import sys
from cohorts import HERE, OUT, PREVIOUS

if __name__=='__main__':
    task=sys.argv.pop(1)
    assert task in ('supervise','vote_pass','evaluate_profiles','report',
                    'paired_geometry','local_server','replay_policy','recordings')
    script=PREVIOUS/(task+'.py')
    sys.argv[0]=str(script)
    runpy.run_path(str(script),run_name='__main__')
