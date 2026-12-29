"""Print OpenNav diagnostics. Other splits intentionally not accepted here."""
from detector import detect,Profile
from analysis_io import load,score,labels,expert
import sys,collections

def run(arm):
    print('prompt',arm)
    records=load('open',arm)
    truth=labels('open')
    if arm=='refute':
        for stop in (True,False):
            for s in (0,1):
                for a in (0,1):
                    block=sorted((r['extra'],k,r['g'],r['b'],r['route'],r['state'],r['near'])
                                for k,rs in records.items() for r in rs if r['extra'] is not None and
                                r['stop']==stop and int(truth[k]['alarm'])==a and int(truth[k]['success'])==s)
                    print('stop',stop,'success',s,'alarm',a,len(block),[v[0] for v in block])
                    if stop and s==a:print(*block,sep='\n')
    for p in [Profile(),Profile(arm,endpoint='specific'),Profile(arm,endpoint='specific',veto=4),
            Profile(arm,endpoint='specific',threshold=1.5,veto=2),
            Profile(arm,endpoint='specific',threshold=0,veto=0)]:
        hit=collections.Counter()
        for k,rs in records.items():
            first=next(((v,r) for r in rs if (v:=detect(r,p))['alarm']),None)
            before=int(truth[k]['alarm'])
            if not first and before:print('lost',k,truth[k]['success'],end=', ')
            if not first:continue
            v,r=first
            s=int(truth[k]['success'])
            if not before:print('new',k,v['reason'],s,end=', ')
            hit[s]+=1
            if not r['stop']:hit[s+2]+=1
        print('\n',p, [hit[i] for i in range(4)])
if __name__=='__main__':
    for a in sys.argv[1:]:run(a)
