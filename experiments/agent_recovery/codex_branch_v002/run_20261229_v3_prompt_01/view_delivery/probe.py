"""Read-only replay of a development alarm. Keep aggregate tool metadata only."""
from pathlib import Path
import json
import re
import sys
import shutil
from types import SimpleNamespace

N=Path(__file__).resolve().parents[1]
ROOT=N.parents[3]
sys.path.insert(0,str(ROOT))
from core.evo_recovery.codex_branch import server
from core.evo_recovery.prompt_branch import EXPLICIT, PromptAgent, Prefix

Q=ROOT/'outputs'/N.relative_to(ROOT/'experiments')
mode=sys.argv[1]
P=Q/'view_delivery'/mode
P.mkdir()
(P/'alarm-001').mkdir()
shutil.copyfile(__file__,P/'probe.py')
cfg=json.loads((Q/'a_pilot/launch.json').read_text())['protocol']
pr=cfg['navigation_prompts']
if mode!='a':
    pr['base']+='\n'+(N/'view_delivery'/(mode+'.txt')).read_text().strip()
(P/'prompt.json').write_text(json.dumps(pr))
source=next((Q/'a_pilot/episodes'/cfg['ids'][0]).glob('attempt-*/alarm-001/snapshot.json'))
view=Prefix(json.loads(source.read_text()),lambda i:source.parents[1]/'rgb'/f'{i:04d}.png')
def emit(**kw):
    with (P/'stats.jsonl').open('a') as f:print(json.dumps(kw),file=f)
    print(kw,flush=True)
trace=SimpleNamespace(root=P,frame=view.frame,image=view.image,event=lambda *args,**kw:None)
with server(P,tier='default',base=pr['base'],specs=EXPLICIT) as api:
    request,receive=api.request,api.read
    def request_public_events(method,args):
        if method=='thread/start':args['experimentalRawEvents']=True
        return request(method,args)
    def counts():
        msg=receive()
        if msg.get('method')=='rawResponseItem/completed':
            row=msg['params']['item']
            kind=row.get('type')
            if kind in ('function_call','custom_tool_call'):
                code=row.get('arguments',row.get('input',''))
                emit(kind=kind,tool=row.get('name'),props=sorted(set(re.findall(r'\.([a-zA-Z_]\w{0,20})',code))),markers=[s for s in ('image(','text(','contentItems','.content','.data','.imageUrl','inputImage','.image_url','input_image','.url','Array.isArray','Object.keys','JSON.stringify(','observe(') if s in code])
            elif kind in ('function_call_output','custom_tool_call_output'):
                o=row.get('output',[])
                items=o if isinstance(o,list) else [o]
                schema_keys=sorted(set(w for i in items for w in re.findall(r'[a-zA-Z_]{2,25}',(i.get('text','') if isinstance(i,dict) else str(i))[:240]) if w.lower() in {'contentitems','content','output','type','string','object','isarray','input_text','input_image','inputtext','inputimage','image','text','image_url','imageurl','url','data','items','result','success','error','iterable','not','undefined','mimetype','value','image_base64','function','array','kind','resulttype'}))
                emit(kind=kind,schema_keys=schema_keys,images=sum(1 for i in items if isinstance(i,dict) and i.get('type') in ('image','input_image','inputImage')),text_length=sum(len(i.get('text','')) if isinstance(i,dict) else len(str(i)) for i in items),types=sorted(set(i.get('type','?') if isinstance(i,dict) else 'str' for i in items)))
        return msg
    api.request=request_public_events
    api.read=counts
    result=PromptAgent(api,pr).review(view,trace)
    emit(verdict=result,unique_frames=len(view.seen))
