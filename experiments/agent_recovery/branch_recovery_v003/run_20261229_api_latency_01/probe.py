"""Replay fixed V1 inputs once per case, without modifying the navigation runs."""
import json, sys, time, getpass, os, http.client as http
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import requests
from PIL import Image
from urllib3.connection import HTTPSConnection
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))
from core.evo_recovery.branch_recovery import LiveReview
from core.evo_recovery.parallel_branch import DelayedReview
from core.evo_recovery import alarm_review_once as v1
OUT=ROOT/'outputs'/Path(__file__).resolve().parent.relative_to(ROOT/'experiments')
OLD=ROOT/'outputs/agent_recovery/branch_recovery_v001/run_20261229_stream_opennav100_01'
NEW=ROOT/'outputs/agent_recovery/branch_recovery_v003/run_20261229_opennav200_01'
def read(p):
    return json.loads(p.read_bytes())
def payload(kind,eid):
    d=(OLD if kind=='stream' else NEW/'asenavln')/'episodes'/eid
    a=d/read(d/'scored.json')['attempt'] if kind=='stream' else sorted(d.glob('attempt-*/alarm-001/snapshot.json'))[0].parents[1]
    sn=read(a/'alarm-001/snapshot.json')
    def image(i):return a/'rgb'/f'{i:04d}.png'
    rev=(DelayedReview if 'alarm_frame' in sn else LiveReview)(sn,image)
    assert len(rev.frames)==18
    meta=dict(expert=kind,episode=eid,frame=sn['frame'],images=len(rev.frames))
    if kind=='stream':
        assert [list(z) for z in rev.frames]==read(a/'alarm-001/review.json')['frames']
        row=next(x for x in map(json.loads,(a/'events.jsonl').read_text().splitlines()) if x.get('job')=='review_v1')
        meta['historical_s']=round(row['elapsed'],3)
    with Image.open(image(0)) as im:meta['size']=im.size
    body=v1.request_body(rev.state,rev.frames,image,'gpt-6.2-sol','high')
    return meta,body
def measure(meta,body,key):
    start=time.perf_counter()
    stamps={}
    size=[0]
    original_send=http.HTTPConnection.send
    connect=HTTPSConnection.connect
    def timed_connect(self,*a,**kw):
        try:return connect(self,*a,**kw)
        finally:stamps['connected']=time.perf_counter()
    def timed_send(self,b):
        if isinstance(b,(bytes,bytearray,memoryview)) and len(b)>8192:
            size[0]+=len(b)
            stamps.setdefault('send_start',time.perf_counter())
            result=original_send(self,b)
            stamps['sent']=time.perf_counter()
            return result
        return original_send(self,b)
    meta['utc']=datetime.now(timezone.utc).isoformat(timespec='seconds')
    try:
        with requests.Session() as s,patch.object(http.HTTPConnection,'send',timed_send),patch.object(HTTPSConnection,'connect',timed_connect):
            s.trust_env=False
            with s.post('https://codebot.one/v1/responses',json=body,headers={'Authorization':'Bearer '+key},
                        allow_redirects=False,timeout=(60,300),stream=True) as r:
                stamps['headers']=time.perf_counter()
                meta['http']=r.status_code
                meta['bytes']=int(r.request.headers['Content-Length'])
                r.raise_for_status()
                data=r.json()
                meta['verdict']=v1.parse_verdict(data,'gpt-6.2-sol','high')
                meta['tokens']=data.get('usage',{}).get('input_tokens')
                meta['cache']=data.get('usage',{}).get('input_tokens_details',{}).get('cached_tokens')
    except Exception as e:
        meta['error']=type(e).__name__
        meta['write_timeout']='write operation timed out' in str(e)
    meta['elapsed_s']=round(time.perf_counter()-start,3)
    meta['sent_or_attempted_bytes']=size[0]
    meta['checkpoints_s']={k:round(t-start,3) for k,t in stamps.items()}
    return meta
def main():
    os.umask(0o077)
    cases=[payload('stream',eid) for eid in ['11','70','140']]+[payload('asena','116')]
    for meta,body in cases:print('prepared',meta,len(json.dumps(body).encode()))
    if '--check' in sys.argv:return
    key=getpass.getpass('READY ')
    assert key.startswith('sk-') and len(key)==67
    with (OUT/'image.jsonl').open('x') as f:
        for meta,body in cases:
            row=measure(meta,body,key)
            print(json.dumps(row),file=f,flush=True)
            print(row,flush=True)
            if row.get('http') in (401,402,403,404,429):break
if __name__=='__main__':main()
