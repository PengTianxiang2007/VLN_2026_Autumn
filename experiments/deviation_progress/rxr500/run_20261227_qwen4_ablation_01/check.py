"""CPU-only checks of generated schemas, prompts and memory state on both paths."""
from jsonschema import Draft7Validator
from context import engine, inputs
from ablated import ARMS,prompts,supervise

def check(arm):
    no_progress=arm=='no_progress'
    observed=[]
    def ask(kind,frames,data):
        observed.append(kind)
        system,schema=prompts(arm,kind,data)
        if kind=='stage':
            assert schema is None
            return 'A'
        if kind=='approach':
            reply={'assessment':'nearby'}
            reply.update({'cue':'door'} if no_progress else {'goal':'stop'})
        else:
            reply={'verdict':'off' if kind=='initial' else 'OFF_ROUTE'}
            if no_progress:
                assert 'words' not in data and 'goals' not in data
                assert all(k not in system for k in ('cuts','proof'))
                if kind=='segment':assert set(data['prior'])=={'last_fact','latest_fork'}
                reply.update(fact='observed doorway',evidence=frames[-1],forks=[])
            else:
                assert all(k not in system for k in ('forks','fact =','latest_fork'))
                if kind=='segment':assert set(data['prior'])=={'proof'} and data['goals']
                if kind=='initial':reply['cuts']=[2,3]
                reply['proof']=[frames[-1]]
        assert set(schema['properties'])==set(reply)
        validator=Draft7Validator(schema)
        validator.validate(reply)
        assert not validator.is_valid(dict(reply,**({'proof':[]} if no_progress else {'fact':'test'})))
        return reply
    result=supervise(arm,'Walk forward. Stop.',[1]*24+[0],ask,engine.fixed10)
    assert observed==['initial','segment','stage','approach']
    assert result['early'] and result['first']['end']==20
    assert set(result['memory'])==({'spatiotemporal'} if no_progress else {'progress'})
    print(arm,'retained',list(result['memory']),'requests',observed)

if __name__=='__main__':
    jobs=list(engine.jobs(inputs()))
    assert len(jobs)==1000 and all(len({c['sha'] for a,c,p in jobs if a==arm})==500 for arm in ARMS)
    for arm in ARMS:check(arm)
