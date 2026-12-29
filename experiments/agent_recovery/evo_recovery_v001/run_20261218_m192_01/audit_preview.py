"""Development-only check of how the local judge handles unsupported labels."""
import sys
from local import OUT, LocalReader, evaluation, judge, read, json
cases=[('116',1,69),('116',1,73),('116',2,126),('171',1,44),('171',2,100),('1284',1,73)]
directory=OUT/'local-v5-sample'
directory.mkdir(exist_ok=True)
with LocalReader(sys.executable,int((OUT/'qwen-01/port').read_text())) as client:
    for e,seq,frame in cases:
        base='h4-dev-asenavln/episode-'+e
        previous=OUT/'local-v3'/base/f'{seq}-current.jsonl'
        r=next((x for x in map(json.loads,previous.read_text().splitlines()) if x.get('frame')==frame and x.get('job')=='judge'),None)
        if r is None:continue
        log=directory/f'{e}-{seq}-{frame}.jsonl'
        with log.open('x') as out:
            clip=evaluation.BlindedClip(OUT/base/'rgb',out)
            reply=judge(client,clip,'judge',r['data'],r['frames'])
        print(e,frame,r['answer']['event'],reply,flush=True)
