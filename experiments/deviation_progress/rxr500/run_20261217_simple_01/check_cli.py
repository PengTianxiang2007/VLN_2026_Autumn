"""Check the actual default entry point with a mock localhost Qwen service."""
import json
import runpy
import sys
import urllib.request
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from core.evo_recovery.simple import checkpoints, monitor

assert list(checkpoints([1]*10+[0])) == [(0,10,True)]
assert list(checkpoints([1]*20)) == [(0,10,False),(10,20,False)]
assert list(checkpoints([2]*18)) == [(0,18,False)]
assert list(checkpoints([0])) == [(0,0,True)]
scores = iter([1.2, 1.0, 2, 1.5])
steps = list(monitor(dict(instruction='test', timeline=[]), [1]*31+[0], lambda *args: next(scores)))
assert not any(row['alarm'] for row in steps)

with TemporaryDirectory() as tmp:
    base = Path(tmp)
    for i in range(26):
        (base / f'{i:04d}.png').write_bytes(str(i).encode())
    sample = base/'input.json'
    sample.write_text(json.dumps(dict(instruction='Test', capture='.', actions=[1]*25+[0])))
    def request(req, timeout):
        body = json.loads(req.data)
        assert body['max_tokens']==1
        parts = body['messages'][1]['content']
        frames = [int(x['text'].split()[-1]) for x in parts[1::2]]
        assert frames == sorted(set(frames)) and 1 <= len(frames) <= 8
        assert frames[-1] == [10,20,25][len(calls)]
        calls.append(frames)
        top = [dict(token='No',logprob=-0.1),dict(token='Yes',logprob=-2.2)]
        choice = dict(message=dict(content='No'),logprobs=dict(content=[dict(top_logprobs=top)]))
        return BytesIO(json.dumps(dict(choices=[choice])).encode())

    for expert,extra in [('asena',[]),('streamvln',['--until-first'])]:
        calls = []
        out = base/expert
        args = [str(ROOT/'scripts/run_memory_supervision.py'),str(sample),'--out',str(out),
                '--budget','25','--port','1234','--expert',expert,*extra]
        with patch.object(sys,'argv',args), patch.object(urllib.request.OpenerDirector,'open',side_effect=request):
            runpy.run_path(args[0],run_name='__main__')
        result = json.loads((out/'result.json').read_text())
        context = json.loads((out/'first_alarm_context.json').read_text())
        assert result['version']=='M13-simple' and result['first']['end']==20
        assert len(calls)==(2 if extra else 3)
        assert context['timeline']==result['memory']['timeline'][:2]
        assert len(calls)==len(result['memory']['timeline'])
        assert 'cv2' not in sys.modules and 'numpy' not in sys.modules
print('OK')
