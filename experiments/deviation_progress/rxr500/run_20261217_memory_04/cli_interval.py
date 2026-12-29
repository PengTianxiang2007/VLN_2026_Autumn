"""Exercise the deployed detector's STOP, memory read, evidence and prefix boundaries."""
from io import BytesIO
import json,runpy,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from core.evo_recovery import route_review_interval as runtime, simple

ROOT=Path(__file__).resolve().parents[4]


def check(test, method):
    until=test=='early'
    version=method
    actions=[1]*24+([0] if test!='none' else [])
    if test=='first':actions=[0]
    with TemporaryDirectory() as td:
        path=Path(td)
        sample=path/'record.json'
        out=path/'out'
        for i in range(len(actions)+1):
            (path/f'{i:04d}.png').write_bytes(bytes([i]))
        sample.write_text(json.dumps(dict(instruction='Go ahead. Stop.',capture='.',actions=actions)))
        argv=[str(ROOT/'scripts/run_memory_supervision.py'),str(sample),'--out',str(out),'--expert','asena',
              '--budget','200','--port','5566','--version',version]+(['--until-first'] if until else [])
        calls=[]
        def serve(req,timeout):
            body=json.loads(req.data)
            parts=body['messages'][1]['content']
            system=body['messages'][0]['content']
            ids=[int(x['text'].split()[-1]) for x in parts[1::2]]
            assert 1<=len(ids)<=8 and ids==sorted(set(ids))
            calls.append(ids[-1])
            if body['max_tokens']==1:
                assert ids[-1]==24 and len(calls)==3
                if test=='base' or (test=='pending' and version in runtime.WITH_CONFLICT_CHECK):
                    assert system==simple.WHOLE and body['allowed_token_ids']==[9175,2665]
                    assert parts[0]['text'].endswith('Proposed STOP at frame 24.')
                    lp=[dict(token='Yes',logprob=-4),dict(token='No',logprob=-0.1)]
                    ans=dict(message=dict(content='No'),logprobs=dict(content=[dict(top_logprobs=lp)]))
                else:
                    assert system==runtime.STAGE and test in ('A','B','C','D','pending')
                    assert body['allowed_token_ids']==[32,33,34,35]
                    ans=dict(message=dict(content='B' if test=='pending' else test))
            else:
                data=json.loads(parts[0]['text'])
                if 'current' in data:
                    assert len(calls)==4 and test=='A'
                    assert data==dict(instruction='Go ahead. Stop.',start=12,current=24,executed='F'*12)
                    answers=dict(goal='Stop.',cue='Another room ahead.',assessment='substantial')
                elif 'words' in data:
                    assert len(calls)==1 and ids[-1]==data['end']
                    answers=dict(cuts=[2,3],fact='hallway',proof=[ids[1]] if len(ids)>1 else [],evidence=ids[-1],
                                 verdict='off' if test in ('first','early') else 'ok',forks=[])
                    if test!='first':
                        answers['forks']=[dict(at=ids[2],exits=['straight hall','left door'],choice=1,via=ids[3])]
                else:
                    assert len(calls)==2 and ids[-1]==data['end']==20 and system==runtime.SEGMENT
                    assert 'grammar' in body['structured_outputs']
                    assert data['executed']=='F'*10
                    if version in ('M181','M189'):
                        assert data['completed']=='Go ahead.'
                    else:
                        assert 'completed' not in data
                    prior=data['prior']
                    assert prior['last_fact']=='hallway' and prior['proof'][0] not in ids
                    assert all(prior['latest_fork'][k] not in ids for k in ('at','via'))
                    answers=dict(verdict='OFF_ROUTE' if test in ('early','pending') else 'ON_ROUTE',
                                 fact='second room',proof=prior['proof'],evidence=20,forks=[])
                ans=dict(message=dict(content=json.dumps(answers)))
            return BytesIO(json.dumps(dict(choices=[dict(ans,finish_reason='stop')],usage={})).encode())
        with patch.object(sys,'argv',argv),patch('urllib.request.OpenerDirector.open',side_effect=serve):
            runpy.run_path(argv[0],run_name='__main__')
        r=json.loads((out/'result.json').read_text())
        m=r['memory']
        assert r['version']==version and len(m['temporal'])==len(calls)-int(test=='A')
        assert calls=={'A':[10,20,24,24],'first':[0],'none':[10,20],'early':[10,20]}.get(test,[10,20,24])
        if test in ('B','none') or (test=='pending' and version=='M192'):
            assert r['first'] is None
        else:
            assert r['first']['reason']==('route' if until else 'stop')
            assert json.loads((out/'first_alarm_context.json').read_text())==m
        if test=='none':
            assert m['unreviewed']==dict(start=20,end=24,executed='FFFF')
        else:assert 'unreviewed' not in m
        if test in ('early','none'):assert 'arrival' not in m['progress']
        else:assert m['progress']['arrival']['frame']==len(actions)-1


if __name__=='__main__':
    for v in runtime.BINARY_END:check('base',v)
    for v in runtime.WITH_CONFLICT_CHECK:check('pending',v)
    for test in ('A','B','C','D','early','first','none','pending'):check(test,'M192')
    check('A','M191')
    print('13 interval CLI checks passed')
