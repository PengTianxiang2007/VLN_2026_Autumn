"""Verify frozen shared prompts, then match development answers by full visible input."""
from types import SimpleNamespace
import sys
from replay import OUT, HERE, key, save
from pairs import events, read
from core.evo_recovery import structured, route_review_interval as m, route_review_stop as approach

def implementation(tag):
    from importlib.util import spec_from_file_location, module_from_spec
    spec=spec_from_file_location('core.evo_recovery.'+tag, HERE/(tag+'_control.py'))
    mod=module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def index(expert, parent, child):
    assert (parent,child) in (('h4','h9'),('h4','hidden'),('h7','h8'))
    base,current=implementation(parent),implementation(child)
    assert (base.REVIEW,base.REVIEW_SCHEMA)==(current.REVIEW,current.REVIEW_SCHEMA)
    run=OUT/(parent+'-dev-'+expert)
    assert (run/'source'/('m192_control.py' if parent=='h4' else parent+'_control.py')).read_bytes()==(HERE/(parent+'_control.py')).read_bytes()
    assert (run/'source/m192_online.py').read_bytes()==(HERE.parents[3]/'core/evo_recovery/m192_online.py').read_bytes()
    dest=OUT/(parent+'-answers')
    dest.mkdir(exist_ok=True)
    n=0
    for eid in (HERE/('dev-alerts-'+expert+'.txt')).read_text().split():
        folder=run/('episode-'+eid)
        assert (folder/'result.json').exists(), eid
        t=SimpleNamespace(image=lambda i:folder/'rgb'/f'{i:04d}.png')
        for r in events(folder):
            if r['kind']!='inference' or r['job']=='invalid_response':
                continue
            job=r['job']
            if job=='choose':
                continue
            if job=='initial':
                system,fmt=structured.SYSTEM,dict(schema=structured.SCHEMA)
            elif job=='segment':
                system,fmt=m.SEGMENT,dict(schema=m.followup_schema(len(r['data']['goals'])),fixed_spacing=m.FIXED_SPACING)
            elif job=='stop':
                system,fmt=m.STAGE,dict(labels={32:'A',33:'B',34:'C',35:'D'})
            elif job=='approach':
                system,fmt=approach.SYSTEM,dict(schema=approach.SCHEMA)
            elif job=='review':
                system,fmt=base.REVIEW,dict(schema=base.REVIEW_SCHEMA,fixed_spacing=True)
            else:
                raise ValueError(job)
            addr=key(t,job,r['frames'],r['data'],system,fmt)
            if 'cached' in r:
                assert addr==r['cached']
            result={k:r[k] for k in ('frames','data','answer')}
            dst=dest/(addr+'.json')
            if dst.exists():
                assert read(dst)==result
            else:
                save(dst,result)
            n+=1
    print('Indexed',n,parent,'responses for',expert)


if __name__=='__main__':
    index(*sys.argv[1:])
