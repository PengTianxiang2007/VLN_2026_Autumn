"""Check the detector interface on a cached trajectory, without any inference."""
import io,json
from unittest.mock import patch
from experiment import HERE,OUT,q,replay,tag,bind,NoForkCase
from jsonschema import Draft7Validator

def test_request():
    _,tasks=bind('full')
    c=next(row for row in tasks if tag(row)=='open_asena-432')
    old=OUT.with_name('run_20261228_qwen4_forkst500_01')/'full/T'/tag(c)
    case=NoForkCase('fixed10',c,OUT/'nonexistent')
    case.lock=io.StringIO()
    writes=[]
    kinds=[]
    with patch.object(replay,'save',lambda path,record:writes.append((path.name,record))):
        while not case.advance():
            original=json.loads((old/f'call-{len(kinds):04d}.json').read_text())
            answer=original['answer']
            if isinstance(answer,dict):answer.pop('forks',None)
            inp=original['input']
            kind=inp['kind']
            if kind=='segment':
                del inp['data']['prior']['latest_fork']
            assert case.pending==inp
            messages,schema=case.request()
            if kind in ('initial','segment'):
                assert 'fork' not in messages[0]['content'].lower()
                assert 'forks' not in json.dumps(schema)
                Draft7Validator(schema).validate(answer)
                assert not Draft7Validator(schema).is_valid(dict(answer,forks=[]))
            else:
                assert messages[0]['content']==(replay.interval.STAGE if kind=='stage' else replay.stop.SYSTEM)
            case.commit(answer,{})
            kinds.append(kind)
    result=writes[-1][1]
    assert writes[-1][0]=='result.json'
    assert all('forks' not in row for row in result['memory']['spatiotemporal'])
    assert 'initial' in kinds and 'segment' in kinds and 'stage' in kinds
    print('Interface test passed',kinds)
if __name__=='__main__':test_request()
