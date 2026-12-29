"""Share the seven scenes, keep physical reference paths and completed tasks together."""
from collections import defaultdict
import gzip
import hashlib
from itertools import combinations
import json

def split(sets, annotations):
    with gzip.open(annotations) as f:
        by_id={str(e['episode_id']):e for e in json.load(f)['episodes']}
    ordered=sets['development']
    groups=defaultdict(lambda:defaultdict(list))
    for i in ordered:
        e=by_id[i]
        q=tuple(map(tuple,e['reference_path']))
        groups[e['scene_id']][min(q,q[::-1])].append(i)
    assert len(groups)==7 and sum(map(len,groups.values()))==24
    pilot,extra,test=set(),set(),set()
    for paths in groups.values():
        # Pre-existing development order. Include the first path per scene in the
        # pilot, and keep both annotations if a path has multiple instructions.
        first,*rest=paths.values()
        pilot.update(first)
        size=sum(len(path) for path in paths.values())
        need=2 if size>=5 else 1
        options=[sorted(i for path in subset for i in path)
                 for n in range(1,len(rest)+1) for subset in combinations(rest,n)
                 if sum(map(len,subset))==need]
        pick=min(options,key=lambda option:hashlib.sha256(('seed100/'+'/'.join(option)).encode()).digest())
        test.update(pick)
        extra.update(i for path in rest for i in path if i not in pick)
    seq=lambda ids:[i for i in ordered if i in ids]
    assert [len(pilot),len(extra),len(test)]==[8,9,9] and pilot|extra|test==set(ordered)
    assert {by_id[i]['scene_id'] for i in pilot}=={by_id[i]['scene_id'] for i in test}==set(groups)
    for paths in groups.values():
        for path in paths.values():
            assert sum(bool(set(path)&group) for group in (pilot,extra,test))==1
    return dict(pilot=seq(pilot),expand=seq(extra),development=seq(pilot)+seq(extra)),seq(test)

def seal(directory,ids):
    directory.mkdir(exist_ok=True)
    path=directory/'hard_test.txt'
    payload=(' '.join(ids)+'\n').encode()
    if path.exists():
        assert path.read_bytes()==payload
    else:
        with path.open('xb') as f:
            f.write(payload)
    return hashlib.sha256(payload).hexdigest()
