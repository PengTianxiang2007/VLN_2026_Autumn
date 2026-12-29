"""Use one cached no-fork trajectory to test frame-only writes, with no inference."""
import io,json
from unittest.mock import patch
from experiment import HERE,OUT,replay,tag,bind,FrameOnlyCase
from variants import PROMPTS
from jsonschema import Draft7Validator

def test_request():
    arms,tasks=bind('dev1')
    RULE=PROMPTS[arms[0]]
    c=next(row for row in tasks if tag(row)=='open_asena-387')
    previous='run_20261228_qwen4_noforks500_01'
    systems=json.loads((HERE.with_name(previous)/'candidate.json').read_text())['systems']
    old=OUT.with_name(previous)/'full/no_forks'/tag(c)
    case=FrameOnlyCase('fixed10',c,OUT/arms[0]/'nonexistent')
    case.lock=io.StringIO()
    writes=[]
    kinds=[]
    expected=[]
    with patch.object(replay,'save',lambda path,record:writes.append((path.name,record))):
        while not case.advance():
            original=json.loads((old/f'call-{len(kinds):04d}.json').read_text())
            answer=original['answer']
            inp=original['input']
            kind=inp['kind']
            assert case.pending==inp
            messages,schema=case.request()
            if kind in ('initial','segment'):
                system=messages[0]['content']
                assert system.count(RULE)==1 and system.replace(RULE+'\n','')==systems[kind]
                f={'at': inp['frames'][0]}
                expected.append([f])
                answer['forks']=[f,{'at':-1}]
                validator=Draft7Validator(schema)
                validator.validate(answer)
                for k in ('exits','via','choice'):
                    assert not validator.is_valid(dict(answer,forks=[{**f,k:1}]))
            else:
                assert messages[0]['content']==(replay.interval.STAGE if kind=='stage' else replay.stop.SYSTEM)
            case.commit(answer,{})
            kinds.append(kind)
    result=writes[-1][1]
    assert writes[-1][0]=='result.json'
    rows=result['memory']['spatiotemporal']
    assert [row['forks'] for row in rows if not row['stop']]==expected
    assert all('invalid_fork' in row['errors'] for row in rows if not row['stop'])
    assert 'initial' in kinds and 'segment' in kinds and 'stage' in kinds
    print('Frame-only schema, storage and no readback passed',kinds)
if __name__=='__main__':test_request()
