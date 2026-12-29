"""Read-only counts of what really entered a subsequent structured VLM request."""
from collections import Counter
from report import HERE,OUT,save,panel
from trials import records
import sys,json

def audit(phase,version):
    counts=Counter()
    for g,k,c in panel(phase):
        if version=='M16' and phase in ('dev','screen'):
            logs=records(phase=='dev',g,k)
        else:
            path=OUT/(version+'_'+phase)/(g+'_'+k)/'requests.jsonl'
            logs=[json.loads(l) for l in path.read_text().splitlines()]
        counts['recordings']+=1
        counts['checkpoints']+=len(logs)
        for i,x in enumerate(logs):
            if 'data' not in x or x['data'].get('proposed_stop') or 'end' not in x['data']:continue
            data=x['data'];answer=x['answer']
            counts['joint']+=1
            counts['stated_forks']+=len(answer['forks'])
            counts['verified_frame_id']+=int(answer['evidence'] in x['frames'])
            if not i:continue
            counts['later']+=1
            counts['redundant_cuts']+=int(bool(answer.get('cuts')))
            counts['repeated_text']+=int(answer['fact']==logs[i-1]['answer']['fact'])
            prev=data.get('prior')
            if not prev:continue
            counts['prior']+=1
            counts['fact']+=bool(prev.get('last_fact'))
            counts['proof']+=bool(prev.get('proof'))
            counts['next_check']+=bool(prev.get('next_check'))
            counts['proof_at_screen']+=bool(prev.get('proof')) and prev['proof'][-1] in x['frames']
            counts['prior_fact_frame']+=prev.get('evidence') in x['frames']
            f=prev.get('latest_fork')
            if f:
                counts['branch']+=1
                counts['branch_frame']+=int(f['at'] in x['frames'])
                counts['branch_resolved']+=int(f['choice']>0)
                counts['branch_two_frames']+=int(f['choice']>0 and {f['at'],f['via']}<=set(x['frames']))
    return counts

def report(name,phases,versions):
    stats={v:sum((audit(p,v) for p in phases),Counter()) for v in versions}
    keys=sorted(set().union(*stats.values()))
    save(HERE/(name+'_reads.csv'),[dict(version=v,**{k:r[k] for k in keys}) for v,r in stats.items()])
    for v,r in stats.items():
        print(v,r['recordings'],'read',r['prior'],'/',r['later'],'forkChoice',r['branch_two_frames'],'proof',r['proof_at_screen'],
                'next',r['next_check'],'cut',r['redundant_cuts'],'repeat',r['repeated_text'])
if __name__=='__main__':report(sys.argv[1],sys.argv[2].split('+'),sys.argv[3:])
