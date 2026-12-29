"""Read the archived captures in-place. Map PNGs to byte ranges for both judges."""
from fetch import INDEX,OUT,ASSETS,CHECKS
from concurrent.futures import ThreadPoolExecutor
import csv,io,json,tarfile,time,hashlib
rows=list(csv.DictReader((INDEX/'capture_index.csv').open()))
out=OUT/'index'
out.mkdir(exist_ok=True)
def index(part):
    path=out/(part+'.json')
    if path.is_file():return
    cases={r['capture_path']:r for r in rows if r['part']==part}
    bykey={r['case']:{'part':part,'case':r['case'],'frames':{},'bytes':0} for r in cases.values()}
    raw=(ASSETS/part).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==CHECKS[part],part
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as tar:
        for info in tar:
            if not info.isfile():continue
            name=info.name.removeprefix('./')
            directory,f=name.rsplit('/',1)
            if directory.endswith('/qwen_supervision'):
                directory=directory.rsplit('/',1)[0]
            r=cases[directory]
            obj=bykey[r['case']]
            start=info.offset_data
            obj['bytes']+=info.size
            if f.endswith('.png'):
                assert raw[start:start+8]==b'\x89PNG\r\n\x1a\n'
                obj['frames'][int(f[:-4])]=[start,info.size]
            elif f in ('episode.json','trace.jsonl','result.json','events.jsonl'):
                data=raw[start:start+info.size]
                if f=='episode.json':
                    ep=json.loads(data)
                    assert str(ep['episode_id'])==r['episode_id']
                    obj['episode']=ep
                elif f=='trace.jsonl':
                    trace=[json.loads(l) for l in data.splitlines() if l.strip()]
                    assert [v['step'] for v in trace]==list(range(int(r['frames'])))
                    assert trace[0]['action_id'] is None
                    obj['actions']=[v['action_id'] for v in trace[1:]]
                    obj['xyz']=[v['pose']['xyz'] for v in trace]
                    obj['terminal']=trace[-1]['terminal']
                elif f=='events.jsonl':
                    evt=[json.loads(l) for l in data.splitlines() if l.strip()]
                    obj['alarm']=next(({k:v.get(k) for k in ('A','B','window_end','robot_frame')} for v in evt if v['kind']=='verdict' and v['deviated']),None)
                    obj['kinds']=sorted({v['kind'] for v in evt})
            else:raise ValueError(f)
    for r in cases.values():
        obj=bykey[r['case']]
        assert obj['bytes']==int(r['bytes']),(obj['bytes'],r['bytes'])
        assert sorted(obj['frames'])==list(range(int(r['frames'])))
        obj['frames']=[obj['frames'][i] for i in range(len(obj['frames']))]
        assert all(k in obj for k in ('alarm','actions','episode'))
    tmp=path.with_suffix('.partial')
    tmp.write_text(json.dumps(bykey,ensure_ascii=False))
    tmp.replace(path)
    print(time.strftime('%T'),part,len(bykey),'indexed',flush=True)
if __name__=='__main__':
    with ThreadPoolExecutor(7) as pool:
        futures=[pool.submit(index,p) for p in sorted(set(r['part'] for r in rows))]
        for fut in futures:fut.result()
