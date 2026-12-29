"""Exercise the CLI without a GPU. Simulate accepted, rejected and absent STOP."""
from io import BytesIO
import json,runpy,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))

def check(version,actions,name,until=False):
    with TemporaryDirectory() as td:
        path=Path(td)
        sample=path/'in.json'
        out=path/'out'
        for i in range(len(actions)+1):
            (path/f'{i:04d}.png').write_bytes(str(i).encode())
        sample.write_text(json.dumps(dict(instruction='Turn left. Stop.',capture='.',actions=actions)))
        argv=[str(ROOT/'scripts/run_memory_supervision.py'),str(sample),'--out',str(out),'--expert','asena',
              '--budget','200','--port','5566','--version',version]+(['--until-first'] if until else [])
        calls=[]
        def serve(req,timeout):
            body=json.loads(req.data)
            parts=body['messages'][1]['content']
            ids=[int(x['text'].split()[-1]) for x in parts[1::2]]
            assert 1<=len(ids)<=8 and ids==sorted(set(ids))
            calls.append(ids[-1])
            if body['max_tokens']==1:
                assert version=='M39' and ids[-1]==len(actions)-1
                assert parts[0]['text'].endswith('Proposed STOP at frame '+str(ids[-1])+'.')
                lp=[dict(token='Yes',logprob=-4),dict(token='No',logprob=-0.1)]
                ans={'message':dict(content='No'),'logprobs':dict(content=[dict(top_logprobs=lp)])}
            elif version=='M119' and 'assessment' in body['structured_outputs']['json']['properties']:
                data=json.loads(parts[0]['text'])
                assert len(calls)>1 and ids[-1]==data['current']==len(actions)-1
                assert data['executed']=='F'*12 and ids[0]==data['start']==12
                ans={'message':dict(content=json.dumps(dict(goal='Stop.',cue='Another room ahead.',assessment='substantial')))}
            else:
                data=json.loads(parts[0]['text'])
                assert ids[-1]==data['end']
                answers=dict(fact='hallway',proof=[ids[1]] if len(ids)>1 else [],evidence=ids[-1],
                             verdict='off' if data['proposed_stop'] or until else 'ok',forks=[])
                if data['proposed_stop'] and len(calls)>1:
                    assert version=='M17' and 'prior' not in data and 'goals' not in data
                    answers.pop('forks')
                    answers.pop('proof')
                else:
                    assert ('cuts' in body['structured_outputs']['json']['properties']) == (len(calls)==1)
                    if len(calls)==1:answers['cuts']=[2,3]
                    if len(calls)>1:assert 'prior' in data
                ans={'message':dict(content=json.dumps(answers))}
            result=dict(choices=[dict(ans,finish_reason='stop')],usage={})
            return BytesIO(json.dumps(result).encode())
        with patch.object(sys,'argv',argv),patch('urllib.request.OpenerDirector.open',side_effect=serve):
            runpy.run_path(argv[0],run_name='__main__')
        r=json.loads((out/'result.json').read_text())
        m=r['memory']
        assert r['version']==version and len(m['temporal'])==len(calls)
        assert calls==[x['end'] for x in m['temporal']]
        assert calls=={'stop':[10,20,24],'first':[0],'none':[10,20],'early':[10,20]}[name]
        if name=='none':assert r['first'] is None and 'arrival' not in m['progress']
        else:
            assert r['first']['reason']==('route' if until else 'stop')
            assert json.loads((out/'first_alarm_context.json').read_text())==m
        if not until and actions[-1]==0:assert m['progress']['arrival']['frame']==len(actions)-1
for v in ('M39','M119'):
    check(v,[1]*24+[0],'stop')
    check(v,[0],'first')
    check(v,[1]*24,'none')
    check(v,[1]*24+[0],'early',True)
from core.evo_recovery.route_review import last_approach,stop_views
a=[1,2,2,1,1,3,1,1,2,2,0]
assert last_approach(a,0,10)==5
assert last_approach(a,0,5)==1
assert last_approach([1,1,3,3,0],2,4)==2
assert stop_views(a,0,5)==stop_views(a[:5],0,5)
print('M39 and M119 entry and causal selection passed')
