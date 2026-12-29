"""Build frozen decision windows on archived StreamVLN action traces."""
import hashlib, json, csv, time
from fetch import ASSETS, HERE, ROOT, OUT, INDEX, CHECKS

def catalog():
    rows=list(csv.DictReader((INDEX/'capture_index.csv').open()))
    frozen=json.loads((INDEX/'cohort500.json').read_bytes())['episodes']
    assert [v['episode_id'] for v in rows]==[v['episode_id'] for v in frozen]
    assert len({r['episode_id'] for r in rows})==len(rows)==500
    assert sum(int(v['frames']) for v in rows)==62866
    return rows

def as_case(r,item):
    ep=item['episode']
    a=item['actions']
    assert item['case']==r['case'] and str(ep['episode_id'])==r['episode_id']
    assert len(a)+1==len(item['frames'])==int(r['frames'])
    assert all(v in (1,2,3) for v in a[:-1]) and a[-1] in (0,1,2,3)
    # The online archive contains executed actions, not original policy messages.
    # Use non-overlapping four-action windows as proxy proposals. No future RGB.
    plans=[[t,a[t:t+4]] for t in range(0,len(a),4)]
    obj=dict(key=r['case'],episode_id=r['episode_id'],part=r['part'],tar_sha256=CHECKS[r['part']],
             frames=item['frames'],instruction=ep['instruction'].strip(),plans=plans,actions=a)
    obj['digest']=hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
    return obj

def available_cases(done):
    parts={}
    for r in catalog():
        if r['case'] not in done:parts.setdefault(r['part'],[]).append(r)
    while parts:
        todo={f.name for f in (OUT/'index').glob('*.tar.json')}
        ready=[name for name in parts if name+'.json' in todo]
        if not ready:
            time.sleep(5)
            continue
        for name in ready:
            batch=json.loads((OUT/'index'/(name+'.json')).read_bytes())
            for r in parts.pop(name):yield as_case(r,batch[r['case']])

if __name__=='__main__':
    cases=sorted(available_cases(set()),key=lambda x:x['key'])
    assert len(cases)==500
    (OUT/'cases.json').write_text(json.dumps(cases,ensure_ascii=False))
    print(len(cases),'episodes',sum(len(v['plans']) for v in cases),'MIA',
          sum(0 not in a for v in cases for t,a in v['plans']),'MOON')
