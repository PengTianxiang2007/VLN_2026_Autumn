"""Local cached one-token probes. No ground truth, score table or scene metadata."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from collections import Counter
import os,argparse,json,time,urllib.request
from sources import DEST,fronts,read,now,ablated
from inquiry import Gate,query,request_hash
from detector import any_question,annotate
from inputs import base
from probe import Judge


def jobs(group,variant):
    path=DEST/'answers'/variant/group
    path.mkdir(exist_ok=True,parents=True)
    for key,c in fronts(group):
        trace=read(DEST/'traces'/group/(key+'.json'))
        gate=Gate()
        m=trace['memory']
        past=[]
        for r in ablated(group,key,trace['records'],'local'):
            annotate(r,past,c['actions'][:r['t']])
            past.append(r)
            r['eligible']=gate.due(r)
            if not r['eligible'] or (group!='open' and not any_question(r)):continue
            t=r['t']
            frames,prompt,ctx=query(r,m['visits'],m['clauses'],c['actions'][:t],variant)
            sha=request_hash(c['instruction'],frames,prompt,ctx)
            dest=path/f'{key}-{t}.json'
            if dest.exists():
                if read(dest)['fingerprint']!=sha:raise ValueError('context changed '+str(dest))
                continue
            yield c,t,frames,prompt,ctx,dest,sha,r['stop']


def run(job):
    c,t,frames,prompt,ctx,dest,sha,stop=job
    log=dest.with_suffix('.jsonl')
    q=Judge(url,base.image,log)
    margin=q.ask({'capture':c['capture'],'instruction':c['instruction']},frames,t,
                 'end' if stop else 'motion',prompt,ctx)
    if args.variant.startswith("refute"):margin=-margin
    dest.with_suffix('.tmp').write_text(json.dumps(dict(t=t,margin=margin,fingerprint=sha)))
    dest.with_suffix('.tmp').replace(dest)
    return t


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('groups',nargs='+')
    cli.add_argument('--variant',choices=['uniform','spatial','refute','refute_uniform','path'],default='spatial')
    cli.add_argument('--dry',action='store_true')
    args=cli.parse_args()
    if not args.dry:
        host='http://127.0.0.1:'+read(DEST/('service'+os.environ.get('JUDGE_SLOT','')+'.json'))['port']
        url=host+'/v1/chat/completions'
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(360):
            try:
                if client.open(host+'/health',timeout=4).status==200:break
            except OSError:pass
            if not (DEST/('service'+os.environ.get('JUDGE_SLOT','')+'.json')).exists():raise RuntimeError('service stopped')
            time.sleep(2)
        else:raise TimeoutError(host)
    for group in args.groups:
        queue=list(jobs(group,args.variant))
        print(now(),args.variant,group,len(queue),Counter(j[-1] for j in queue),flush=True)
        if args.dry:continue
        with ThreadPoolExecutor(3) as pool:
            for i,t in enumerate(pool.map(run,queue),1):
                if i%25==0 or i==len(queue):print(now(),i,flush=True)
