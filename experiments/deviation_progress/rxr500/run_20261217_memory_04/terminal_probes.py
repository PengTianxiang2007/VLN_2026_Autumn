"""OpenNav designs, based on independent semantic observations at STOP."""
import base64,json,time,urllib.request
from core.evo_recovery import structured,simple,route_review,structured_replay,simple_replay
from legacy_prompts import STAGE,FINAL,NEAR,NEIGHBORHOOD,SPATIAL

GROUND_STAGE="""An indoor robot proposes to STOP. Use the ordered front views to locate it along the ORIGINAL instruction. An earlier room, the wrong instance of a repeated landmark, or a place already left behind cannot be used as evidence of arrival.
Identify the requested stopping place in a short quote (goal). Describe the CURRENT camera's actual position relative to that place, using the final view and the observed approach (cue). Cite one frame ID showing this. Keep each phrase short.
Classify the walk now:
A = on its way but still a substantial walk (more than about three metres) from the goal, supported by a visible remaining passage or distance.
B = at the correct stopping area or within three metres, including a small undershoot or a camera turned away.
C = wrong room, branch, landmark instance or stuck elsewhere.
D = missed a required turn or passed the destination and moved away.
U = uncertain from the views. The absence of a landmark alone is not enough to reject the stop."""
GROUND_SCHEMA=structured.obj(goal=structured.TEXT,cue=structured.TEXT,evidence=structured.INT,
    stage={'type':'string','enum':list('ABCDU')})

# Recognition from a final view vs recollection of seeing the target anywhere earlier.
AT_GOAL="""Review a proposed STOP after indoor navigation. Does the LAST image place the robot at the requested stopping area or within a few steps of it (about three metres)? Earlier images show the approach and help identify the correct doorway, object or room. They do not by themselves establish where it stopped. A target still across a large room, a required room still to enter, a wrong location or a place already passed and left behind is a No. A small gap, being turned away or a slightly different approach is acceptable. Answer Yes or No only."""

TOLERANT=SPATIAL.replace('Allow normal tolerance around an entrance.',
    'Allow up to about three metres of walking distance from a valid stopping point. '
    'A small offset from the intended landmark counts as met. Judge the gap to the stopping area, '
    'not the centre of an object. F covers at most 0.25 m and may be blocked. L and R turn 15 degrees.')

DISTANCE="""A navigation expert proposes to stop. The last image is its current camera position. Earlier images show how it approached. Use the original instruction to identify the requested stopping point. A small gap, a few steps (about three metres), or the correct landmark just to the side or behind are acceptable. A target still across a substantial stretch of floor, a different room still to enter, a different instance or overshooting and walking away would require further navigation. Is there clear visual evidence that substantial additional travel is needed to reach the intended stopping area? Answer Yes or No only."""

BOUNDARY='\n'.join([
    STAGE.splitlines()[0],
    'A. On the intended route but with substantial walking or a required room transition still ahead.',
    'B. Already in the immediate target area (within a few steps, about three metres), including a small shortfall, slightly past it or facing away.',
    *STAGE.splitlines()[3:]])
RELATION="""An indoor robot has proposed to stop. Check the actual position of the camera using ordered front views of the approach. Describe the place the camera occupies now, then identify the final target and required spatial relation from the original instruction. Use a short phrase for each. Earlier pictures distinguish instances and show what has actually been crossed.
Choose the relation supported by the images:
near = within a few steps of the intended position, even facing away or having taken a detour.
short = another room or significant stretch of floor must still be traversed. Seeing a landmark does not establish that you reached it.
elsewhere = the approach shows a different branch, room or instance.
past = the robot passed the requested place and moved well away.
unknown = the views do not distinguish these cases. The absence of a landmark alone is insufficient."""
RELATION_SCHEMA=structured.obj(place=structured.TEXT,required=structured.TEXT,
    relation={'type':'string','enum':['near','short','elsewhere','past','unknown']})

FINAL_SCHEMA=structured.obj(required=structured.TEXT,seen=structured.TEXT,
    judgment={'type':'string','enum':['local','unfinished','wrong','unknown']})
NEAR_SCHEMA=structured.obj(goal=structured.TEXT,separation=structured.TEXT,
    proximity={'type':'string','enum':['near','far','different','uncertain']})
SCALE_SCHEMA=structured.obj(goal=structured.TEXT,cue=structured.TEXT,
    assessment={'type':'string','enum':['nearby','substantial','incompatible','uncertain']})
ONE_QUESTION=(STAGE.rsplit('Return exactly',1)[0]+
    'The robot proposes STOP. Give the route stage in "stage". Then identify the intended '
    'stopping place and check the actual remaining walk in the last views.\n'+
    NEIGHBORHOOD.split('The images are chronological first-person views. ')[1])
ONE_SCHEMA=structured.obj(stage={'type':'string','enum':list('ABCD')},**SCALE_SCHEMA['properties'])
CURRENT_FIRST=(NEIGHBORHOOD.split('Return JSON:')[0]+
    """Start with "cue": in one sentence describe where the camera actually stands now
and what visibly separates it from the requested stopping area. Do not infer that the target
is further down a corridor just because the corridor continues. A missing landmark, a
cropped view or turning away is insufficient evidence of remaining travel. Choose uncertain
if these are the only reasons for doubt. Then quote the final requirement in "goal".
Return JSON. assessment is """+NEIGHBORHOOD.split('assessment is ')[1])
CURRENT_SCHEMA=structured.obj(cue=structured.TEXT,goal=structured.TEXT,
                              assessment=SCALE_SCHEMA['properties']['assessment'])
SPACE_SCHEMA=structured.obj(requirement=structured.TEXT,approach=structured.TEXT,current=structured.TEXT,
    result={'type':'string','enum':['met','unfinished','bypassed','relation','unclear']})

def recent(a,end):
    boundaries=[];s=0
    for i in range(1,end):
        f=a[s:i].count(1)
        if f>=5 or (i-s>=12 and f) or i-s>=18:
            s=i;boundaries.append(i)
    return sorted({*boundaries[-2:],s,(s+end)//2,end})

def option(port,folder,log,ids,data,system=STAGE,actions=None):
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    items=[dict(type='text',text=data)]
    labels=[]
    for i in ids:
        img='data:image/png;base64,'+base64.b64encode((folder/f'{i:04d}.png').read_bytes()).decode()
        line=f'Frame {i}'
        if actions is not None and labels:
            line+=' after '+''.join('SFLR'[v] for v in actions[last:i])
        labels.append(line)
        last=i
        items.extend([dict(type='text',text=line),dict(type='image_url',image_url=dict(url=img))])
    body=dict(model='route53-qwen27b',max_tokens=1,temperature=0,seed=2,logprobs=True,top_logprobs=20,
        allowed_token_ids=[32,33,34,35],chat_template_kwargs={'enable_thinking':False},
        messages=[dict(role='system',content=system),dict(role='user',content=items)])
    req=urllib.request.Request(f'http://127.0.0.1:{port}/v1/chat/completions',json.dumps(body).encode(),
        headers={'Content-Type':'application/json'})
    t=time.monotonic()
    with http.open(req,timeout=240) as f:raw=json.load(f)
    choice=raw['choices'][0]
    label=choice['message']['content']
    assert label in ('A','B','C','D')
    vals={e['token']:e['logprob'] for e in choice['logprobs']['content'][0]['top_logprobs']}
    lp={k:vals.get(k,min(vals.values())) for k in 'ABCD'}
    out=dict(answer=label,lp=lp,data=data,frames=ids,seconds=time.monotonic()-t,usage=raw['usage'])
    if actions is not None:out['intervals']=labels
    print(json.dumps(out,ensure_ascii=False),file=log)
    return label

def structured_stop(port,folder,log,text,schema,ids,data):
    return structured_replay.qwen(port,folder,log,system=text,schema=schema)(ids,data)

PRIOR_NOTE="""
The prior is a fallible record made before this proposed STOP. Its past observations can help identify rooms and repeated objects. Verify them against the images. A recorded goal or an earlier sighting does not establish the current position."""


def ask(name,port,folder,log,original,actions,start,end,prior=None):
    if name=='verify_relation':name='spatial_goal'
    assert len(actions)==end and 0 not in actions
    if name in ('verify_near','verify_far'):
        from core.evo_recovery import route_review_stop
        from probe import STOP,FAR
        ids,_=route_review_stop.approach(original,actions)
        return simple_replay.qwen(port,folder,log)(original,ids,STOP if name=='verify_near' else FAR,
                                                   f'Proposed STOP at frame {end}.')
    if name.startswith('notes_'):
        from core.evo_recovery import route_review_stop
        assert isinstance(prior,list) and all(x['frame']<=start for x in prior)
        ids,data=route_review_stop.approach(original,actions)
        notes='Observed along the way:\n'+'\n'.join('Frame %s: %s'%(x['frame'],x['fact']) for x in prior)
        if name=='notes_stage':
            return option(port,folder,log,simple.route_views(actions,end),
                          'Navigation instruction: '+original+'\n'+notes,STAGE+
                          '\nEarlier notes are fallible. Check them against images.')
        if name=='notes_radius':
            return structured_stop(port,folder,log,
                NEIGHBORHOOD+'\nEarlier notes are fallible. Check them against images.',SCALE_SCHEMA,
                ids,dict(data,observations=prior))
        assert name=='notes_approach'
        from ledger import DESTINATION
        return simple_replay.qwen(port,folder,log)(original,ids,DESTINATION,notes)
    if name=='stage_stop':
        return option(port,folder,log,simple.route_views(actions,end),
                      'Navigation instruction: '+original+'\nProposed STOP at frame '+str(end)+'.')
    if name in ('stage_motion','stage_scale'):
        from core.evo_recovery import route_review_stop
        ids=simple.route_views(actions,end)
        if name=='stage_scale':
            nearby,_=route_review_stop.approach(original,actions)
            ids=sorted(set(ids[::2]+nearby[::-2]))
        motion='F is a forward attempt of up to 0.25 m. L/R turn left/right by 15 degrees. Commands between images need not imply successful travel.'
        return option(port,folder,log,ids,'Navigation instruction: '+original,STAGE+'\n'+motion,actions)
    if name in ('camera_first','camera_only'):
        from core.evo_recovery import route_review_stop
        ids,data=route_review_stop.approach(original,actions)
        prompt=CURRENT_FIRST
        schema=CURRENT_SCHEMA
        if name=='camera_only':
            prompt=prompt.replace(' Then quote the final requirement in "goal".','')
            schema=structured.obj(cue=structured.TEXT,assessment=SCALE_SCHEMA['properties']['assessment'])
        return structured_stop(port,folder,log,prompt,schema,ids,data)
    if name in ('joint_route','joint_turn'):
        ids=(simple.route_views(actions,end) if name=='joint_route'
             else route_review.stop_views(actions,start,end))
        data=dict(instruction=original,current=end,executed=''.join('SFLR'[i] for i in actions))
        return structured_stop(port,folder,log,ONE_QUESTION,ONE_SCHEMA,ids,data)
    if name in ('guided_stage','guided_spatial','guided_gap'):
        assert prior is not None
        if name=='guided_stage':
            text='Navigation instruction: '+original+'\nPrior: '+json.dumps(prior,ensure_ascii=False)
            return option(port,folder,log,simple.route_views(actions,end),text,STAGE+PRIOR_NOTE)
        if name=='guided_spatial':
            ids=route_review.stop_views(actions,start,end)
            data=dict(instruction=original,commands=''.join('SFLR'[i] for i in actions),current=end,prior=prior)
            return structured_stop(port,folder,log,SPATIAL+PRIOR_NOTE,SPACE_SCHEMA,ids,data)
        forward=[i for i,v in enumerate(actions) if v==1]
        ids=sorted({end,*[forward[-j] for j in (1,3,6,9,12,16) if j<=len(forward)]})
        data=dict(instruction=original,start=ids[0],current=end,executed=''.join('SFLR'[i] for i in actions[ids[0]:]),prior=prior)
        return structured_stop(port,folder,log,NEIGHBORHOOD+PRIOR_NOTE,SCALE_SCHEMA,ids,data)
    if name in ('ground','approach_stage','at_goal','at_last'):
        ids=(simple.route_views(actions,end) if name in ('ground','at_goal')
             else route_review.stop_views(actions,start,end))
        if name.startswith('at_'):
            return simple_replay.qwen(port,folder,log)(original,ids,AT_GOAL,f'Proposed STOP at frame {end}.')
        return structured_stop(port,folder,log,GROUND_STAGE,GROUND_SCHEMA,ids,
                               dict(instruction=original,current=end))
    if name in ('vicinity','interval','entire','radius','turn_gap'):
        if name=='vicinity':
            forward=[i for i,v in enumerate(actions) if v==1]
            ids=sorted({end,*[forward[-j] for j in (1,3,6,9,12,16) if j<=len(forward)]})
        elif name=='radius':
            forward=[i for i,v in enumerate(actions) if v==1]
            anchor=forward[-12] if len(forward)>=12 else 0
            ids=[anchor+x for x in simple.route_views(actions[anchor:],end-anchor)]
        elif name=='turn_gap':
            ids=route_review.stop_views(actions,start,end)
        else:
            anchor=start if name=='interval' else 0
            ids=[anchor+x for x in simple.route_views(actions[anchor:],end-anchor)]
        data=dict(instruction=original,start=ids[0],current=end,executed=''.join('SFLR'[i] for i in actions[ids[0]:]))
        return structured_stop(port,folder,log,NEIGHBORHOOD,SCALE_SCHEMA,ids,data)
    if name in ('spatial_goal','tolerant'):
        ids=route_review.stop_views(actions,start,end)
        data=dict(instruction=original,commands=''.join('SFLR'[i] for i in actions),current=end)
        return structured_stop(port,folder,log,TOLERANT if name=='tolerant' else SPATIAL,SPACE_SCHEMA,ids,data)
    if name in ('distance','distance_turn'):
        ids=recent(actions,end) if name=='distance' else route_review.stop_views(actions,start,end)
        return simple_replay.qwen(port,folder,log)(original,ids,DISTANCE,f'Proposed STOP at frame {end}.')
    if name=='near':
        steps=[i for i in range(max(0,end-20),end) if actions[i]==1]
        ids=sorted({end,*steps[::-3][:3]})
        return structured_stop(port,folder,log,NEAR,NEAR_SCHEMA,ids,dict(instruction=original,current=end))
    if name in ('stage','boundary','turn_stage'):
        ids=route_review.stop_views(actions,start,end) if name=='turn_stage' else simple.route_views(actions,end)
        return option(port,folder,log,ids,'Navigation instruction: '+original,BOUNDARY if name=='boundary' else STAGE)
    if name=='relation':
        ids=route_review.stop_views(actions,start,end)
        return structured_stop(port,folder,log,RELATION,RELATION_SCHEMA,ids,dict(original=original,final=end))
    if name in ('local','approach','current'):
        ids=recent(actions,end) if name=='local' else route_review.stop_views(actions,start,end)
        if name=='current':ids=[end]
        return structured_stop(port,folder,log,FINAL,FINAL_SCHEMA,ids,dict(original=original,final=end))
    raise KeyError(name)
