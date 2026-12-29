"""Pairwise visual evidence using the frozen model's Yes/No logits."""
import urllib.request,urllib.error,json,math,time
from pathlib import Path
from inputs import ROOT,OUT,base,now
STOP="""You evaluate an indoor robot at the instant it proposes to stop. Frames are ordered front camera views, ending at its current position. Using the last approach and the original instruction, decide if the robot is now close enough to the intended destination. Match the correct landmark instance, room, side and approach. A near miss of less than three metres is acceptable. The final object can be beside or just behind the camera. A similar object in a different location is not enough. Only the final position matters here. Is the robot within about three metres walking distance of the intended stopping point? Answer Yes or No."""
class Judge:
    def __init__(self,url,image,log):
        assert url.startswith('http://127.0.0.1:')
        self.url,self.image,self.log=url,image,log
        self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def ask(self,case,ids,t,job,prompt,context):
        assert 0<len(ids)<=8 and ids==sorted(set(ids)) and ids[0]>=0 and ids[-1]==t
        items=[dict(type='text',text='Instruction: '+case['instruction']+'\n'+context)]
        for i in ids:
            image=self.image(ROOT/case['capture']/f'{i:04d}.png')
            items.extend([dict(type='text',text=f'Frame {i}'),dict(type='image_url',image_url=dict(url=image))])
        payload=dict(model=base.MODEL,temperature=0,seed=2,max_tokens=1,logprobs=True,top_logprobs=20,
            allowed_token_ids=[9175,2665],chat_template_kwargs={'enable_thinking':False},
            messages=[dict(role='system',content=prompt),dict(role='user',content=items)])
        req=urllib.request.Request(self.url,json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
        for attempt in range(3):
            info=dict(time=now(),end=t,job=job,ids=ids,context=context,attempt=attempt)
            start=time.monotonic()
            try:
                with self.http.open(req,timeout=180) as f:ans=json.load(f)
                top=ans['choices'][0]['logprobs']['content'][0]['top_logprobs']
                lp={x['token']:x['logprob'] for x in top}
                # Raw top-k logits precede the token mask. If one answer falls
                # below top-k, keep only the conservative observable margin.
                floor=min(lp.values())
                assert ans['choices'][0]['message']['content'] in ('Yes','No')
                lp={k:lp[k] for k in ('No','Yes') if k in lp}
                delta=lp.get('No',floor)-lp.get('Yes',floor)
                info['floor']=floor
                assert math.isfinite(delta)
                base.log(self.log,dict(info,seconds=time.monotonic()-start,lp=lp,usage=ans['usage']))
                return round(delta,5)
            except Exception as exc:
                msg=str(exc)
                if isinstance(exc,urllib.error.HTTPError):msg+=exc.read(600).decode()
                base.log(self.log,dict(info,error=msg,seconds=time.monotonic()-start))
                if attempt==2:raise
                time.sleep(2)

WHOLE="""The images show key moments in the agent's path from start to its STOP proposal, in chronological order. Check progress in the SAME sequence as the route description. Distinguish repeated similar locations using the approach. Focus on where the camera ended, not on whether it took a perfect route. This is indoor walking. Within a few steps of the intended spot is good. Would you accept this as successful navigation? Answer Yes or No only."""
FAR="""You are auditing a stop decision in a real house. Only the last view is current; earlier views show the approach. The final destination can have just passed out of view. A small error on the same side of the same room is acceptable. Look for a skipped section, wrong branch, or significant overshoot. Do these images indicate the robot has stopped in the wrong place, still more than three metres away by foot? Reply Yes or No only."""
LOCAL="""You see the robot's current front view. The agent believes it has reached its destination. Check the final landmark and spatial relation against what is actually visible and what could be immediately beside the camera. Could this plausibly be the correct stopping area in the instruction? Answer Yes or No only."""

def spread(a,t):
    # Use a movement clock, giving rotations less weight than translation.
    if not t:return [0]
    ids=[0]
    for i,act in enumerate(a,1):
        ids.extend([i]*(3 if act==1 else 1))
    return sorted({ids[round(j*(len(ids)-1)/7)] for j in range(8)})

def approach(a,t,steps):
    f=[i for i,act in enumerate(a) if act==1]
    return sorted({t,*(f[-j] if j<=len(f) else 0 for j in steps)})

def terminal(r,c,t):
    a=c['actions'][:t]
    short=approach(a,t,(1,3,6,9,12,16,20))
    full=spread(a,t)
    recent=approach(a,t,(2,5,9,14))
    return {name:r.ask(c,ids,t,name,prompt,'Proposed STOP at frame '+str(t)+'.')*sign
        for name,ids,prompt,sign in [('near',short,STOP,1),('global',full,WHOLE,1),('far',recent,FAR,-1),('local',[t],LOCAL,1)]}
