"""Transient interface test. No benchmark routes, commands, scores, or environment calls."""
import sys, os, json
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent/"t2_harness"))
import run

key=sys.stdin.readline().strip()
assert key
os.environ['RECOVERY_API_KEY']=key
os.environ['RECOVERY_RESPONSES_ENDPOINT']='https://codebot.one/v1/responses'
v=run.configure('responses','gpt-6.2-sol','high')
seen=[]
with TemporaryDirectory() as temp:
    root=Path(temp)
    image=root/'fixture.png'
    Image.new("RGB",(96,96),(18,168,49)).save(image)
    def dispatch(name,args):
        print('tool',name,flush=True)
        if name=='observe' and not seen:
            seen.append(name)
            return dict(frame=0,remaining=20), [('frame 0',image)]
        if name=='handoff' and seen and args['choice']=='A' and args['frame']==0:
            assert 'green' in args['reason'].lower(), 'Color mismatch'
            seen.append(name)
            return dict(done=True), []
        raise AssertionError('Unexpected tool selection')
    v.base.run_codex(root, 'Tool protocol test. Call observe with frames [0]. Then call handoff with choice A, frame 0, evidence 0, target test, and the single English color name of the observed image as the reason. No other calls.',v.base.TOOLS,dispatch,
            lambda:seen==['observe','handoff'],model=v.MODEL,effort=v.EFFORT)
    assert seen==['observe','handoff']
    print('OK',v.MODEL,v.EFFORT,'synthetic RGB and handoff')
    if (root/'usage.jsonl').exists():
        for row in (root/'usage.jsonl').read_text().splitlines():
            usage=json.loads(row)
            print('Returned model and reasoning effort',usage['model'],usage['effort'])
