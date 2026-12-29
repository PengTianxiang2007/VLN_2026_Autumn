"""Count actual requests passing the fork object and check the write-only ablation."""
import json
import sys
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
twin=HERE.with_name('run_20261228_qwen4_forkst500_01')

def read(file):
    return json.loads(file.read_bytes())

def folder(exp):
    return ROOT/'outputs'/exp.relative_to(ROOT/'experiments')/'full'

def inspect(case):
    counts=Counter()
    result=read(case/'result.json')
    for n in range(result['calls']):
        spec=read(case/f'call-{n:04d}.json')['input']
        kind,data=spec['kind'],spec['data']
        counts[kind]+=1
        if kind=='segment':
            prior=data['prior']
            assert set(prior)=={'last_fact','latest_fork','proof'}
            if prior['latest_fork'] is not None:
                counts['with_prior_fork']+=1
        elif kind=='initial':assert 'prior' not in data
        elif kind=='stage':assert isinstance(data,str)
        else:assert kind=='approach' and set(data)=={'instruction','start','current','executed'}
    counts['has_read']=int(counts['with_prior_fork']>0)
    counts['records_written']=len({f['at'] for w in result['memory']['spatiotemporal'] for f in w['forks']})
    return counts

def audit(arm):
    exp=twin if arm=='T' else HERE
    assert (HERE/'prompts.py').read_bytes()==(twin/'prompts.py').read_bytes()
    run=folder(exp)
    assert read(run/'status.json')['phase']=='complete'
    tags=read(exp/'split.json')['all']
    by_tag={}
    with ThreadPoolExecutor(6) as pool:
        for key,n in zip(tags,pool.map(inspect,[run/arm/t for t in tags])):
            by_tag[key]=n
    counts=sum(by_tag.values(), Counter())
    official=read(exp/'full/summary.json')[arm]
    assert len(by_tag)==500 and counts['records_written']==official['forks']
    assert sum(counts[k] for k in ('initial','segment','stage','approach'))==official['calls']
    if arm=='T_no_read':assert counts['with_prior_fork']==0
    report={k:counts[k] for k in ('initial','segment','stage','approach','with_prior_fork','has_read','records_written')}
    (HERE/f'inputs_{arm}.json').write_text(json.dumps(dict(totals=report,per_case=by_tag),indent=2)+'\n')
    print(arm,report)

if __name__=='__main__':
    audit(sys.argv[1])
