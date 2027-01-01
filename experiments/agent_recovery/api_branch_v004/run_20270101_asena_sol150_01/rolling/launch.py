"""Rolling follow-up. The matrix and scoring are owned by the original run."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
import fcntl
import os
from pathlib import Path
import signal
import tempfile
import time
import traceback

from common import HERE, LOCAL, OUT, OLD, TARGET, WORK, check, read, save, digest, utc, register
import dispatch
import handoff
import metrics
from pipeline import DynamicPool, Work
import design, arms, routes, branches
import spare
from scripts import v3b_api_pool
from scripts.v3b_pool import broker


def log(*args):
    print(utc(),*args,flush=True)


def pin(write):
    files = {p.name:digest(p) for p in LOCAL.iterdir() if p.suffix in ('.py','.sh')}
    manifest = WORK/'manifest.json'
    record = dict(files=files,registered_launch=digest(OUT/'launch.json'),api_limit=15,
                  priority=['A2/A4','A1/A3','B1/B2/B3','C'],
                  single_card='C',pilot_per_arm=5)
    if write and not manifest.exists():
        folder = WORK/'source'
        folder.mkdir(exist_ok=True)
        for name in files:
            (folder/name).write_bytes((LOCAL/name).read_bytes())
        save(manifest,dict(record,utc=utc()))
    if manifest.exists():
        old = read(manifest)
        check(all(old[k]==v for k,v in record.items()) and all(
              digest(WORK/'source'/p)==v for p,v in files.items()),'changed rolling scheduler')


@contextmanager
def own_dispatcher():
    with (OUT/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        check(not dispatch.stopping(),'paused by operator')
        yield



class Workers:
    def __init__(self,pool,path):
        self.pool,self.path = pool,path
        self.proc,self.consecutive,self.retry = {},{},{}
        self.enabled = set()

    def poll(self):
        for lane,p in list(self.proc.items()):
            if p.poll() is None:
                continue
            self.pool.disconnected(lane)
            del self.proc[lane]
            if lane in self.enabled and not dispatch.stopping():
                self.consecutive[lane] = self.consecutive.get(lane,0)+1
                log('world exited',lane,p.pid,p.returncode)
                check(self.consecutive[lane]<=3,'repeated world startup failures '+lane)
                self.retry[lane] = time.monotonic()+10

    def fill(self):
        for lane in sorted(self.enabled-self.proc.keys()):
            if self.retry.get(lane,0)>time.monotonic():
                continue
            model = self.pool.navs[lane.rsplit('.',1)[0]]
            self.proc[lane] = handoff.launch('rolling/world.py',[lane],WORK/'logs'/lane,
                                               model['gpu'],model['uuid'],self.path)
            log('world',lane,self.proc[lane].pid)

    def release_solo(self,extra):
        # No reader was admitted, and the last C continuation has returned.
        # Leave the main run untouched while waiting for a full pair.
        with self.pool.cv:
            if self.pool.work.assignment or self.pool.leases or self.pool.readers:
                return
            if any(a=='C' and v=='ready' for (a,_),v in self.pool.work.state.items()):
                return
            self.enabled.clear()
        for p in self.proc.values():
            handoff.close(p)
        self.poll()
        for tag in list(extra.navs):
            self.pool.retire(tag)
            del self.pool.navs[tag]
            extra.release(tag)
            log('returned spare navigation card',tag)

    def close(self):
        self.pool.finish()
        self.enabled.clear()
        for p in self.proc.values():
            handoff.close(p)
        self.poll()


def card_limits(old_pairs,drained,extra,work):
    blocked,size = set(),4
    live = [t for t,v in work.state.items() if v in ('ready','active')]
    c = sum(t[0]=='C' for t in live)
    # A lone card without an MDW may start C. After C is exhausted, wait for
    # a viable pair rather than reserving an idle model indefinitely.
    free = sum(i not in blocked and spare.idle(v,'mdw') for i,v in extra.inventory.items())
    enough = bool(c or old_pairs or extra.readers or extra.navs or extra.pending or free>=2)
    need_nav = enough and len(extra.navs)<size and len(live)>len(old_pairs)+len(extra.navs)
    need_mdw = enough and len(extra.readers)<size and len(live)-c>len(old_pairs)+len(extra.readers)
    return blocked,need_nav,need_mdw


def public_cards(inventory):
    return {i:{k:v[k] for k in ('used','free','busy')} for i,v in inventory.items()}


def rolling(schedule,path,extra,executor):
    work = Work(schedule)
    v3b_api_pool.configure(15)
    pool = DynamicPool(OUT,routes.credentials(),work)
    pool.drained()
    last_scan = last_save = 0
    released = {}
    with broker.publish(path,'broker',pool), ExitStack() as cleanup:
        workers = Workers(pool,path)
        cleanup.callback(workers.close)
        while True:
            pairs,drained = {},True
            workers.poll()

            now = time.monotonic()
            stopping = dispatch.stopping()
            with pool.cv:
                if stopping:
                    pool.finish()
                work.advance(executor)
                report = work.state_report()
                review = work.waiting_for_review()
                limits = card_limits(pairs,drained,extra,work)
            if stopping or review:
                if not report['in_flight']:
                    dispatch.status('paused' if stopping else 'review_required',**report)
                    return None
            if len(report['accepted'])==8:
                return released
            if now-last_scan>=5 and not stopping:
                last_scan = now
                extra.tick(*limits)

                if not pairs and extra.navs and not extra.readers and not extra.pending:
                    workers.release_solo(extra)
            navs = {k:dict(v,borrowed=True) for k,v in pairs.items()}
            navs.update(extra.navs)
            readers = dict(pairs,**extra.readers)
            for k,r in navs.items():
                released.setdefault(k,dict(nav_pid=r['nav_pid'],server=r.get('server',-1)))
            for k,r in extra.readers.items():
                released.setdefault(k,dict(nav_pid=-1,server=r['server']))
            if not stopping:
                new = pool.add(navs,readers)
                workers.enabled.update(new)
                workers.fill()
                if new:
                    last_save = 0
            if now-last_save>=10:
                last_save = now
                phase = ('draining' if stopping else 'running' if report['in_flight'] else
                         'loading' if extra.pending else 'available' if navs else 'watching_gpus')
                dispatch.status(phase,scheduler='rolling',api_limit=pool.limit,
                            cards=public_cards(extra.inventory),loading=extra.pending,
                            navs={k:v['gpu'] for k,v in navs.items()},
                            readers={k:v['qwen_gpu'] for k,v in readers.items()},
                            clients={k:v.pid for k,v in workers.proc.items()},**report)
            time.sleep(2)


def start(schedule):

    with tempfile.TemporaryDirectory(prefix='v004-rolling-',dir='/tmp') as tmp:
        path = Path(tmp)
        (path/'key').write_bytes(os.urandom(32))
        with ThreadPoolExecutor(max_workers=2) as executor, spare.Spares(path) as extra:
            released = rolling(schedule,path,extra,executor)
    if released is None:
        return
    dispatch.status('validating',scheduler='rolling')
    result = metrics.finish()
    save(OUT/'completion.json',result)
    dispatch.status('checking_release',scheduler='rolling',result=result)
    okay = handoff.verify_release(released)
    (OUT/'done').touch()
    dispatch.status('complete' if okay else 'complete_release_pending',scheduler='rolling',result=result)


def main():

    parser = argparse.ArgumentParser()
    how = parser.add_mutually_exclusive_group()
    how.add_argument('--check',action='store_true')

    args = parser.parse_args()
    if (OUT/'done').exists():
        log('already complete')
        return
    schedule = register(not args.check)
    if (OUT/'launch.json').exists():
        pin(False)
    prompts = design.protocol()['navigation_prompts']
    effective = {a:arms.prompts_for(a,prompts) for a in metrics.ARMS}
    if not args.check and not (OUT/'prompts.json').exists():
        save(OUT/'prompts.json',effective)
    if (OUT/'prompts.json').exists():
        check(read(OUT/'prompts.json')==effective,'prompts changed')
    points = [branches.load_point(design.SOURCE,eid)['meta'] for _,eid in schedule[-1][2]]
    if not args.check and not (OUT/'points.json').exists():
        save(OUT/'points.json',points)
    if (OUT/'points.json').exists():
        check(read(OUT/'points.json')==points,'C replay evidence changed')
    for arm in metrics.ARMS:
        arms.install(arm)
    if not args.check:
        metrics.prepare_baselines()
    cards = spare.devices()
    log('checked queue and inventory',public_cards(cards))
    if args.check:
        return
    WORK.mkdir(exist_ok=True)
    with own_dispatcher():
        try:
            pin(True)
            dispatch.status('initializing',scheduler='rolling')
            for sig in (signal.SIGTERM,signal.SIGINT):
                signal.signal(sig,lambda *_:(OUT/'pause').touch())
            start(schedule)
        except BaseException as exc:
            dispatch.status('failed',scheduler='rolling',error=type(exc).__name__)
            traceback.print_exc()
            raise


if __name__=='__main__':
    os.umask(0o077)
    main()
