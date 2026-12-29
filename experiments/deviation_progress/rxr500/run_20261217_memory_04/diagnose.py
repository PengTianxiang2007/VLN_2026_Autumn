"""Only after prediction. Navigation metrics never pass through a model input."""
from report import *
from functools import lru_cache

@lru_cache(None)
def native(run):
    entries=[json.loads(l) for l in (run/'result.json').read_text().splitlines()]
    return {str(x['episode_id']):x for x in entries}

def diagnose(phases,version):
    assert set(phases)<=set(('dev','screen','larger'))
    data=[]
    for phase in phases:
        for (g,k,c),r in zip(panel(phase),score(phase,version)):
            assert g=='open' and r['key']==k
            path=ROOT/c['capture'];root=path.parents[3]
            m=native(root)[r['episode']]
            assert root/m['capture']==path
            assert float(m['success'])==r['success'] and abs(m['spl']-r['spl'])<1e-6
            data.append(dict(**r,os=int(m['os']),ne=m['ne'],ndtw=m['ndtw']))
    for who in ['asena','streamvln']:
        print(who)
        for title,target in [('hit',lambda x:not x['success'] and x['alarm']), ('miss',lambda x:not x['success'] and not x['alarm']),
                             ('false alarm',lambda x:x['success'] and x['alarm'])]:
            a=[r for r in data if r['expert']==who and target(r)]
            if not a:continue
            print(title,len(a),'ever near',sum(x['os'] for x in a),'median NE',round(median(x['ne'] for x in a),2),
                  'median nDTW',round(median(x['ndtw'] for x in a),3),'calls',round(mean(x['calls'] for x in a),2))
    save(OUT/('diagnostic_'+'_'.join(phases)+'_'+version+'.csv'),data)
    return data
if __name__=='__main__':diagnose(sys.argv[1].split('+'),sys.argv[2])
