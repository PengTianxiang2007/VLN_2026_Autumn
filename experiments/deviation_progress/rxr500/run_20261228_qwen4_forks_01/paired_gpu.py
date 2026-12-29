"""Run the same fixed10 server on two leased GPUs when one cannot hold the model."""
import itertools
import os
import re
import signal
import subprocess
import time

def install(gpu):
    def allowed(card):
        return card['healthy'] and not card['pids'] and card['free'] >= 26500 and card['busy'] < 80

    def pick(cards, taken, excluded):
        if taken and not any(gpu.OUT.glob("worker-*/resident.json")):
            return None
        available = sorted((i for i,c in cards.items() if i not in taken | excluded and allowed(c)),
                           key=lambda i:-cards[i]['free'])
        for a,b in itertools.combinations(available,2):
            lease = gpu.lease([a,b])
            if not lease:
                continue
            try:
                fresh = gpu.probe()
                if all(g in fresh and fresh[g]['uuid'] == cards[g]['uuid'] and allowed(fresh[g]) for g in (a,b)):
                    lease.second = b
                    return a,lease,fresh
            except BaseException:
                lease.close()
                raise
            lease.close()

    def spawn(choice, slots):
        a,lease,cards = choice
        ids = [a,lease.second]
        session = gpu.OUT/('worker-'+str(time.time_ns()))
        session.mkdir()
        uuid = ','.join(cards[i]['uuid'] for i in ids)
        cmd = [str(gpu.VENV/'bin/python'),'-Bu',str(gpu.HERE/'worker.py'),str(session)]
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=uuid, CUDA_DEVICE_ORDER='PCI_BUS_ID')
        gpu.save(session/'launch.json',dict(start=gpu.utc(),cards=ids,uuid=uuid,slots=2,
                 inventory=cards,command=cmd))
        with (session/'engine.log').open('xb') as log:
            p = subprocess.Popen(cmd,cwd=gpu.ROOT,stdin=subprocess.DEVNULL,stdout=log,
                                 stderr=subprocess.STDOUT,env=env,start_new_session=True)
        print(gpu.utc(),'loading pair',ids,p.pid,session.name,flush=True)
        return p,lease,ids,session
    gpu.pick, gpu.spawn = pick,spawn

def execute(session, worker):
    import llama_backend as backend
    config = worker.load(session/'launch.json')
    assert len(config['cards']) == 2 and os.environ['CUDA_VISIBLE_DEVICES'] == config['uuid']
    arguments = backend.arguments
    def paired(slots):
        args = arguments(slots)
        args[args.index('.*=CUDA0')] = '.*token_embd.*=CUDA0'
        return args + ['--split-mode','layer','--tensor-split','1,3']
    def residency(log):
        text = log.read_text(errors='replace')
        layers = re.search(r'offloaded (\d+)/(\d+) layers to GPU',text)
        buffers = re.findall(r'(\S+) model buffer size\s*=\s*([.\d]+) MiB',text)
        assert layers and layers[1] == layers[2] and int(layers[1]) >= 40
        assert {d for d,m in buffers if float(m)>0} == {'CUDA0','CUDA1'}, buffers
        assert abs(sum(float(m) for d,m in buffers)-32977.80) < 1, buffers
        assert all(t.startswith('blk.40.') for t in re.findall(r'unused tensor (\S+)',text))
        assert 'using CUDA0 backend' in text and 'using CPU backend' not in text
        host = [float(m) for m in re.findall(r'CUDA_Host compute buffer size\s*=\s*([.\d]+) MiB',text)]
        assert all(m <= 1024 for m in host)
        return dict(layers=int(layers[1]),buffers=buffers,vision='CUDA0',host_graph_mib=host)
    backend.arguments,backend.residency = paired,residency
    def interrupt(sig, frame):
        raise SystemExit(128 + sig)
    signal.signal(signal.SIGTERM,interrupt)
    tasks = worker.verify()
    with worker.serve(session, config['slots']) as path:
        worker.execute(path,tasks,session,config['slots'])
