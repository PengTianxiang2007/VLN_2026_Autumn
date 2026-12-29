"""OpenNav-100. Restore only junction frame IDs to the no-spatial recovery interface."""
import signal
import subprocess
import sys
import time
from pathlib import Path
import follow as f
import repair

LAYER = 'fork_at'
DESCRIPTION = ('Read temporal and progress memory plus executed actions. Records can be incomplete. '
               'In spatial memory, "at" is the frame ID where a junction or choice of entrances was visible.')
spatial_policy = f.policy
spatial_install = f.install
prepare_run = f.prepare


def policy(layer):
    assert layer == LAYER
    v = spatial_policy('spatial')
    v.SolEpisode.version = v.SolEpisode.version.removesuffix('-no-spatial-v2') + '-spatial-at-v1'
    next(t for t in v.base.TOOLS if t['name']=='memory')['description'] = DESCRIPTION
    return v


def anchors(memory):
    return [{'at': item['at']} for item in memory['spatial']]


def default_frames(base, memory, frame, moves):
    visible = f.project(memory, 'spatial')
    # The shared selector requires a choice flag. Never use or expose the real choice.
    visible['spatial'] = [dict(at=item['at'], choice=0) for item in anchors(memory)]
    for row in visible['temporal']:
        row['fact'] = ''
    return base.evidence_views(visible, frame, moves)


def install(base, layer):
    assert layer == LAYER
    spatial_install(base,'spatial')
    class AtOnly(base.Alarm):
        def dispatch(self, name, args):
            if self.final is None and name=='observe' and not args['frames']:
                ids = default_frames(base,self.ep.monitor.memory,self.t.frame,self.moves)
                return self.state(), self.images(ids)
            result, images = super().dispatch(name,args)
            if name=='memory' and 'memory' in result:
                result['memory']['spatial'] = anchors(self.ep.monitor.memory)
            return result, images
    base.Alarm = AtOnly


def prepare(layer, ids, workers, card):
    root = prepare_run(layer, ids, workers, card)
    cfg = f.full.read(root/'launch.json')
    source = Path(__file__).resolve()
    cfg['source'][str(source.relative_to(f.h.ROOT))] = f.full.digest(source)
    f.shutil.copyfile(source, root/'source'/source.name)
    cfg.update(spatial_fields=['at'], matched_ablation='spatial')
    f.full.update(root/'launch.json', cfg)
    return root


def start(root, gpu, key, jobs):
    env = f.h.model_environment('streamvln',gpu)
    env['CUDA_VISIBLE_DEVICES'] = subprocess.check_output(
        ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'], text=True).strip()
    with (root/f'restart-{gpu}-{time.time_ns()}.log').open('xb') as log:
        f.spawn([str(f.h.model_python('streamvln')),'-Bu',str(Path(__file__).resolve()),'worker',str(root),str(gpu)],
                key,jobs,env=env,cwd=f.h.model_root('streamvln'),stdout=log,stderr=subprocess.STDOUT)
    print(f.full.now(),'started',gpu,jobs[-1].pid)
    return jobs[-1]


LATER = (0,6,5)


def prior_active():
    return subprocess.run(['tmux','-L','peng-vln','has-session','-t','=mem300-follow100'],
                          stderr=subprocess.DEVNULL).returncode == 0


def second(root):
    while prior_active():
        time.sleep(8)
    if len(list((root/'locks').iterdir())) >= len(f.full.read(root/'launch.json')['ids']):
        return
    output=root/'secondary'
    output.mkdir()
    try:
        f.check_gpu(4,37000)
        print(f.full.now(),'loading second supervisor on GPU 4')
        with f.local_server(4,'route53-qwen27b',output,max_seqs=14,
                            kv_bytes=5*1024**3,eager_read=True) as url:
            (output/'port.tmp').write_text(str(f.urlsplit(url).port))
            (output/'port.tmp').replace(output/'port')
            print(f.full.now(),'second supervisor ready')
            while True:
                time.sleep(30)
    except (RuntimeError,BlockingIOError):
        print(f.full.now(),'GPU 4 unavailable, using primary supervisor')


def run_pool(root,key):
    helper=subprocess.Popen([sys.executable,'-Bu',str(Path(__file__).resolve()),'second',str(root)],
                            stdin=subprocess.DEVNULL)
    check=repair.l.check_gpu
    def available(gpu, minimum):
        if gpu in LATER and helper.poll() is None and not (root/'secondary'/'port').exists():
            raise RuntimeError('Waiting for progress ablation and second supervisor')
        return check(gpu,minimum)
    repair.l.check_gpu=available
    try:
        repair.pool(root,key)
    finally:
        repair.l.check_gpu=check
        f.close([helper])


def main(key):
    repair.start=start
    assert len(set(f.h.BASE['ids']))==100
    for cycle in range(4):
        ids=f.missing(LAYER)
        if not ids:
            return
        while True:
            try:
                f.check_gpu(2,37000)
                break
            except RuntimeError:
                time.sleep(20)
        service=f.h.OUTPUT/(f.HERE.name+'_service_at_'+str(time.time_ns()))
        service.mkdir()
        print(f.full.now(),'Spatial-AT 普通分组2',len(ids),'Qwen 2, experts 7 1 3, then 0 6 5 with Qwen 4')
        try:
            with f.local_server(2,'route53-qwen27b',service,max_seqs=14,
                                kv_bytes=8*1024**3,eager_read=True) as url:
                root=prepare(LAYER,ids,[7,1,3,*LATER],2)
                (root/'service'/'port').write_text(str(f.urlsplit(url).port))
                print(f.full.now(),root.name,'ready')
                run_pool(root,key)
        except (RuntimeError,BlockingIOError) as exc:
            print(f.full.now(),type(exc).__name__,str(exc)[:200])
            time.sleep(20)
        subprocess.run([sys.executable,'-B',str(f.HERE/'efficiency.py')])
    if f.missing(LAYER):
        raise RuntimeError('Unscored episodes remain')


if __name__=='__main__':
    signal.signal(signal.SIGTERM,f.terminate)
    if sys.argv[1]=='second':
        second(Path(sys.argv[2]))
        sys.exit(0)
    key=sys.stdin.readline().strip()
    if not key:
        raise ValueError('Expected credential on stdin')
    f.policy, f.install = policy, install
    if sys.argv[1]=='worker':
        root,gpu=Path(sys.argv[2]),int(sys.argv[3])
        if gpu in LATER and (root/'secondary'/'port').exists():
            navigate=f.full.navigate
            def secondary_worker(card):
                f.full.SERVICE=root/'secondary'
                navigate(card)
            f.full.navigate=secondary_worker
        repair.worker(root,gpu,key)
    else:
        main(key)
