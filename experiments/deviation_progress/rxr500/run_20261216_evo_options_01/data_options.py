"""Old archive readers and the isolated ASENA validation recordings."""
from cohorts import GUARD, HERE, OUT, ROOT, read, sha
from meter import loaded
from observations import observe
from inputs import windows


def sample(group, use_place=False):
    def make(i,h,c,e):
        if use_place:
            p=OUT/'place'/group/(i['key']+'.json')
            y=read(p)
            assert y['key']==i['key']
            e['place']=y['evidence']
        return i,h,c,e
    if group in ('dev','a','b'):
        for i,h,c,e in loaded(group,['repeat','trail','end','stage','ledger']):
            expert=i['key'].split('-')[0] if group=='dev' else 'streamvln'
            yield make(dict(i,expert=expert),h,c,e)
    elif group=='validation':
        seal=read(HERE/'validation_sealed.json')
        assert all((OUT/'readings'/(k+'.json')).is_file() for k in seal['front'])
        for k,hash_value in seal['front'].items():
            p=OUT/'rgb'/(k+'.json')
            r=OUT/'scores'/(k+'.json')
            assert sha(p)==hash_value and sha(r)==seal['truth'][k]
            label=read(r)
            i=dict(group=group,expert='asena',key=k,scene=label['scene'],episode=label['episode_id'],
                   success=int(label['success']),spl=float(label['spl']))
            ev=read(OUT/'readings'/(k+'.json'))
            c=read(p)
            h=ev['windows']
            assert ev['key']==c['key']==label['key']==k
            assert [(w['start'],w['end'],w['stop']) for w in h]==list(windows(c['actions']))
            yield make(i,h,c,ev['extra'])
    else:
        raise ValueError('Only development and validation are allowed here')


def examples_for(group,use_place=False):
    return [(i,h,list(observe(h,c,e))) for i,h,c,e in sample(group,use_place)]
