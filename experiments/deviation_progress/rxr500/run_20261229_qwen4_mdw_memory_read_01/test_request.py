"""Compare one cached multi-stage MDW trajectory at the actual model boundary."""
import io, json
from unittest.mock import patch
from experiment import bind,PHASES,OUT,replay,tag,load,ReadbackCase,KEEP,CANDIDATE,MDW

def test():
    arms,tasks=bind('full1')
    key='open_streamvln-244'  # includes STOP stage A and a second approach query
    c=next(row for row in tasks if tag(row)==key)
    split=next(k for k in PHASES if key in load(MDW/'split.json')[k])
    folder=OUT.with_name(MDW.name)/PHASES[split]/'MDW'/key
    expected=load(folder/'result.json')
    assert any(f['choice'] for w in expected['memory']['spatiotemporal'] for f in w['forks'])
    for v in arms:
        writes=[]
        case=ReadbackCase('fixed10',c,OUT/'dry'/v/key)
        case.lock=io.StringIO()
        kinds=set()
        with patch.object(replay,'save',lambda p,x:writes.append((p.name,x))):
            while not case.advance():
                rec=load(folder/f'call-{len(case.records):04}.json')
                ref=rec['input']
                kind=ref['kind']
                kinds.add(kind)
                data=ref['data']
                if kind=='segment':
                    data['prior']={k:data['prior'][k] for k in KEEP[v]}
                    if not data['prior']: del data['prior']
                    if 'proof' not in KEEP[v]:del data['goals']
                assert case.pending==ref
                messages,schema=case.request()
                if kind in ('initial','segment'):
                    assert messages[0]['content']==CANDIDATE['systems'][kind]
                    assert set(schema['required'])==set(rec['answer'])
                else:
                    assert messages[0]['content']==(replay.interval.STAGE if kind=='stage' else replay.stop.SYSTEM)
                case.commit(rec['answer'],{})
        result=writes[-1][1]
        assert kinds=={'initial','segment','stage','approach'}
        assert result['memory']==expected['memory'] and result['first']==expected['first']
        print(v,'MDW writes unchanged for identical answers, all four calls verified')
if __name__=='__main__':test()
