"""Check commitment, native action reproducibility and geometry after all tasks finish."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import gzip
import importlib.util
import json
from run_open import locked_policy,train,score,HERE,ROOT,OUT
from core.evo_handoff.rules import choose
from paired import table,dump,describe,compact,compare

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--geometry',action='store_true')
    args=p.parse_args()
    paths=list((OUT/'open').glob('episode-*/scored.json'))
    if len(paths)!=100:
        print('open locked',len(paths),'of 100')
        return
    ids,controls,policy=locked_policy()
    assert train.read(OUT/'launch.json')['protocol']['policy']==controls['policy']
    data=score.load_records(out=OUT,blocks=[ids],stages=['open'])[0]
    tasks={str(x['episode_id']):x for x in json.load(gzip.open(score.ASSET/'opennav100/rand100.json.gz'))['episodes']}
    assert set(ids)==set(tasks)=={s['eid'] for _,s in data} and len(data)==100
    if args.geometry:
        from physical_audit import audit
        audit(data,tasks,ROOT,HERE,{'open':['open']})
        return
    spec=importlib.util.spec_from_file_location('historical',train.WATCH/'report.py')
    historical=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(historical)
    def one(item):
        folder,s=item
        assert controls['policy']==s['policy_digest'] and s['block']=='open'
        for key,bank in (('choice',policy),('default',{})):
            assert s[key]==(choose(s['context'],s['available'],bank) if s['context'] else 'A')
        r=score.collect(folder,s,tasks[s['eid']],controls,True)
        old=historical.native(s['eid'])
        assert old['seed']==r['seed'] and old['instruction']==s['instruction']
        r.update(r2=old['success'],r2_spl=old['spl'],r2_match=int(old['actions']==s['outcomes']['A']['actions']))
        return r
    with ThreadPoolExecutor(4) as pool:rows=list(pool.map(one,data))
    info=score.summary(rows)
    info.update(r2=describe(rows,'r2'),r2_check=compare(rows,'r2','native'),r2_match=sum(r['r2_match'] for r in rows))
    print(*(k+' '+compact(info[k]) for k in score.MAIN),'R2 exact',info['r2_match'])
    table(HERE/'paired.csv',rows)
    dump(HERE/'summary.json',info)


if __name__=='__main__':main()
