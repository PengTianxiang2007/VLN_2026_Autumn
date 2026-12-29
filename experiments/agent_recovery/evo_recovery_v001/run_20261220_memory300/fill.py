"""Complete missing IDs only, leaving every previous score intact."""
import os
import signal
import sys
import time
from types import SimpleNamespace
from urllib.parse import urlsplit
import launch as l

h, full = l.h,l.full
prefix=l.HERE.name
control='run_20261219_stream_t2_codebot_sol_high_01'


def missing(layer):
    base=h.OUTPUT/(control if layer=='control' else prefix+'_'+layer)
    ids=full.read(base/'launch.json')['ids']
    roots=[base,*h.OUTPUT.glob(prefix+'_fill_'+layer+'_*')]
    done={p.parent.name[8:] for root in roots for p in (root/'episodes').glob('*/scored.json')}
    return [i for i in ids if i not in done]


def prepare(layer,ids,card,workers):
    name=prefix+'_fill_'+layer+'_'+str(time.time_ns())
    args=SimpleNamespace(backend='responses', model=l.MODEL,effort=l.EFFORT,ids=ids,
                         gpus=workers[:len(ids)],supervisor_gpu=card,run_id=name)
    os.environ['RECOVERY_API_KEY']='offline-config-only'
    try:
        root,cfg=h.prepare(args)
    finally:
        os.environ.pop('RECOVERY_API_KEY',None)
    for fn in ('mask.py','launch.py','fill.py'):
        path=l.HERE/fn
        cfg['source'][str(path.relative_to(h.ROOT))]=full.digest(path)
        l.shutil.copyfile(path,root/'source'/fn)
    cfg.update(layer='full' if layer=='control' else layer,
               label='普通分组2' if layer=='full' else '福利分组2',supplement=layer)
    full.update(root/'launch.json',cfg)
    return root


def main(group,pid,key):
    card,workers,layers=l.GROUPS[group]
    if group=='benefit':
        layers=['control',*layers]
    else:
        path=l.HERE/'extra300.txt'
        h.BASE=dict(h.BASE,ids=path.read_text().split(),benchmark='r2r',manifest_sha256=full.digest(path))
    print(full.now(),group,'queued after',pid)
    while os.path.exists('/proc/'+str(pid)):
        time.sleep(10)
    if not any(missing(a) for a in layers):
        print(full.now(),'all scored')
        return
    while True:
        try:
            l.check_gpu(card,41400)
            for gpu in workers:
                l.check_gpu(gpu,30000)
            break
        except RuntimeError:
            time.sleep(30)
    service=h.OUTPUT/(prefix+'_service_'+group+'_'+str(time.time_ns()))
    service.mkdir()
    with l.local_server(card,'route53-qwen27b',service,max_seqs=14,kv_bytes=10*1024**3,eager_read=True) as url:
        for attempt in range(3):
            for layer in layers:
                ids=missing(layer)
                if not ids:
                    continue
                print(full.now(),layer,len(ids),'missing')
                root=prepare(layer,ids,card,workers)
                (root/'service'/'port').write_text(str(urlsplit(url).port))
                try:
                    l.pool(root,key)
                except RuntimeError as exc:
                    print(full.now(),str(exc))
            if not any(missing(a) for a in layers):
                break
    remaining={layer:missing(layer) for layer in layers}
    print(full.now(),'missing',remaining)
    if any(remaining.values()):
        raise SystemExit(1)


if __name__=='__main__':
    signal.signal(signal.SIGTERM,l.terminate)
    key=sys.stdin.readline().strip()
    assert key
    main(sys.argv[1],int(sys.argv[2]),key)
