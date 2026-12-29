"""Exercise the actual CLI and JSON writer on two archived OpenNav prefixes.

Use matching saved replies instead of a model. Check one early alarm and one
STOP alarm, including the optional early exit and the saved recovery context.
"""
import csv
import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from lite import HERE, ROOT, OUT, sources, cohort
from adapter import Responses
import run_recording


def exercise(folder, key, sample, reference):
    answers = Responses('open',key)
    history = sources.source('open',key)
    def windows(reader):
        for w in history['windows']:
            answers.active = reader.end = w['end']
            yield w

    class ArchivedJudge:
        def __init__(self,*unused):
            pass

        def ask(self,case,ids,t,job,prompt,context):
            return answers.ask(ids,t,job,prompt,context)

    def stage(case,image,url,log,t,ids):
        return answers.stage(t,ids)

    script = ROOT/'scripts/run_memory_supervision.py'
    output = folder/key
    case = folder/(key+'.json')
    case.write_text(json.dumps(dict(capture=str(ROOT/sample['capture']),
                                    instruction=sample['instruction'],actions=sample['actions'])))
    args = [str(script), str(case), '--out', str(output), '--port', '1', 
            '--budget','500','--expert',sources.expert(key),'--until-first']
    with patch.object(sys,'argv',args), patch.object(run_recording,'Judge',ArchivedJudge), \
            patch.object(run_recording,'stage',stage), patch.object(run_recording,'run',windows), \
            patch('extract.Encoder',side_effect=AssertionError('Unexpected vision model')), \
            patch('socket.socket.connect',side_effect=AssertionError('No network for replay')):
        runpy.run_path(str(script),run_name='__main__')
    result = cohort.read(output/'result.json')
    assert result['version']=='M13-diff' and result['memory']['motion_source']=='gray_mean_abs_diff_gt_1'
    context = cohort.read(output/'first_alarm_context.json')
    first = result['first']
    assert first['frame']==int(reference['first'])==context['at']
    assert first['reason']==reference['reason']
    assert not first['stop']==bool(int(reference['early']))
    assert context['decision']['effective_at'] is None and not context['return_verified']
    assert len(result['memory']['frames'])==first['frame']+1
    assert result['memory']['physical_visits'] and result['memory']['clauses']
    print(key, first['frame'], first['reason'], 'prefix checked')


if __name__=='__main__':
    data=dict(sources.fronts('open'))
    with (Path(os.environ['ABL_OUT'])/'pairs.csv').open() as f:
        records={x['key']:x for x in csv.DictReader(f) if x['group']=='open' and x['mode']=='diff'}
    with TemporaryDirectory(dir=OUT) as path:
        for k in ['streamvln-781','asena-469']:
            exercise(Path(path),k,data[k],records[k])
