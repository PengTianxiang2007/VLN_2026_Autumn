"""Local four-way audit of progress, current place, missed passage, or overshoot."""
import hashlib,json,math,time,urllib.request
from base_pass import cohort
from inputs import base
ROOT,now,read=cohort.ROOT,cohort.now,cohort.read
from pathlib import Path
import sys
sys.path.insert(0,str(cohort.PILOT))
import sources
from core.evo_recovery.relations import evidence,render

INSTRUCTION="""You are following indoor navigation instructions in a real house. Only the last image is current. Compare the last approach, turns and the sequence of openings with the original instruction. Look for the correct instance of repeated landmarks. A memory annotation is an unverified hint. Judge where the agent is right now, not whether it took the shortest path.
A. Plausible route and still a substantial walk (over three metres) to finish.
B. At the correct destination area or within a few steps (about three metres walking distance), even if facing away or slightly beyond it.
C. Currently off route in a different place, having taken a wrong branch, skipped a required transition or got stuck.
D. Continued well beyond the intended stop, moving away from it.
If a wrong turn has already been corrected judge the current place. Do not require the object to be visible in the last view. Answer with a single letter A, B, C or D."""


def query(memory,info,actions,arm):
    if arm not in ('graph','even','blind','blind_even'):raise ValueError(arm)
    ids,hint=render(memory,info,actions,uniform=arm in ('even','blind_even'))
    assert 0<=min(ids)<=max(ids)==len(actions) and ids==sorted(set(ids)) and len(ids)<=8
    user='Original instruction: '+memory['instruction']+'\n'+hint
    label='A STOP has been proposed, not executed.' if info['stop'] else 'Navigation is still in progress.'
    if not arm.startswith('blind'):user+='\n'+label
    stamp=hashlib.sha256(json.dumps([INSTRUCTION,user,ids]).encode()).hexdigest()
    return dict(ids=ids,user=user,digest=stamp,t=len(actions))


def ask(url,image,q):
    parts=[dict(type='text',text=q['user'])]
    for t in q['ids']:
        parts.extend([dict(type='text',text=f'Frame {t}'),dict(type='image_url',image_url=dict(url=image(t)))])
    body=dict(model=base.MODEL,max_tokens=1,seed=2,temperature=0,logprobs=True,top_logprobs=20,
              allowed_token_ids=[32,33,34,35],chat_template_kwargs={'enable_thinking':False},
              messages=[dict(role='system',content=INSTRUCTION),dict(role='user',content=parts)])
    req=urllib.request.Request(url,json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    began=time.monotonic()
    for attempt in range(3):
        try:
            with opener.open(req,timeout=180) as resp:ans=json.load(resp)
            choice=ans['choices'][0]
            assert choice['message']['content'] in list('ABCD')
            logits={x['token']:x['logprob'] for x in choice['logprobs']['content'][0]['top_logprobs']}
            floor=min(logits.values())
            values=[logits.get(z,floor) for z in 'ABCD']
            assert all(map(math.isfinite,values))
            return dict(**q,at=now(),lp=values,floor=floor,usage=ans['usage'],attempts=attempt+1,
                        seconds=round(time.monotonic()-began,5))
        except Exception:
            if attempt==2:raise
            time.sleep(2)


class Opportunity:
    """Bounded checks. A later check must get a new approach, not just another turn."""
    def __init__(self):
        self.count=0
        self.last=-1
        self.moved=0
        self.closed=False

    def due(self,r,info,actions):
        if self.closed:return False
        self.closed=bool(r['stalled'] or r['alarm'] or r['stop'])
        if r['stalled']:return False
        if r['stop']:return True
        self.moved+=r['advanced']
        if self.count>=2:return False
        if self.count and self.moved<5 and not (r['alarm'] or info['confirmed_revisit']):return False
        if (r['alarm'] or info['confirmed_revisit'] or
            (r['advanced'] and (r['b'] or r['raw']==2 or info['repeated_visits']>=2 or
             (info['left'] and r['seg']>=1)))):
            self.count+=1
            self.last=r['t']
            self.moved=0
            return True
        return False
