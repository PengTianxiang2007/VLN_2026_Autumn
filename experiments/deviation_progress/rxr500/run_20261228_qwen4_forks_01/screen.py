"""Matched-prefix prompt diagnostics. Never mix single responses with stored trajectory results."""
import csv,hashlib
from collections import Counter
from experiment import ForkCase, HERE, OUT, G, save, load, tag

def keys():
    # One previously rated window per available class per trajectory. Never sent as input.
    chosen={}
    rows=list(csv.DictReader((HERE/'dev_views.csv').open()))
    for r in sorted(rows,key=lambda r:hashlib.sha256((r['tag']+'/'+r['start']).encode()).digest()):
        if r['split_visible']!='uncertain':
            chosen.setdefault((r['tag'],r['split_visible']),int(r['start']))
    return {t+'_'+str(n):(t,n,k) for (t,k),n in chosen.items()}

def panel(tasks):
    by_tag={tag(c):c for c in tasks}
    return [dict(by_tag[t], key=by_tag[t]['key']+'_'+str(n)) for t,n,_ in keys().values()]

class Screen(ForkCase):
    def advance(self):
        if self.records:
            assert len(self.records)==1
            save(self.folder/'result.json',self.records[0])
            self.lock.close()
            return True
        t,n=tag(self.c).rsplit('_',1)
        # Original fixed10 Q4 prefix has zero branches on all development recordings.
        request=load(OUT.with_name(G.name)/'fixed10'/t/f'call-{int(n)//10:04d}.json')['input']
        assert request['data']['start']==int(n) and request['kind'] in ('initial','segment')
        assert request['data'].get('prior',{}).get('latest_fork') is None
        self.pending=request
        return False

def report(phase,arms):
    d=HERE/phase
    d.mkdir(exist_ok=True)
    results={}
    for a in arms:
        counts=Counter()
        rows=[]
        for name,(t,n,k) in keys().items():
            item=load(OUT/phase/a/name/'result.json')
            frames=item['input']['frames']
            forks=item['answer']['forks']
            kept=[f for f in forks if f['at'] in frames and len({x.strip() for x in f['exits'] if x.strip()})>=2]
            counts[k]+=1
            counts[k+'_nonempty']+=bool(kept)
            counts['extra']+=max(0,len(kept)-1)
            counts['invalid']+=len(forks)-len(kept)
            counts['unsupported']+=item['answer']['evidence'] not in frames
            rows.append(dict(tag=t,start=n,visible=k,proposed=forks))
        results[a]=dict(counts)
        save(d/(a+'.json'),rows)
    save(d/'summary.json',results)
    print(results)
