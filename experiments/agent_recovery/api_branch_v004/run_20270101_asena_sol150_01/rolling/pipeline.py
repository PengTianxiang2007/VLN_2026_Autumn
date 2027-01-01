"""Persistent worlds pull work from the frozen matrix. No score enters prioritization."""
from collections import Counter
import time

from common import OUT, BATCHES, check, utc
from scripts.v3b_api_pool import ApiBroker
from scripts.v3b_pool import broker
import metrics


def outcome(task):
    arm,eid = task
    folder = OUT/arm/'episodes'/eid
    if not folder.exists():
        return 'ready'
    if (folder/'scored.json').is_file():
        return 'scored'
    if (folder/'review.json').exists() or len(list(folder.glob('attempt-*/failure.json')))>=6:
        return 'review'
    return 'ready'


def verify(arm,final):
    info = metrics.summarize(arm,final=final)
    expected = (29 if arm=='C' else 150) if final else 5
    check(info['scored']>=expected,'missing accepted rows '+arm)
    return info['scored']


class Work:
    def __init__(self,schedule):
        self.order = [tuple(t) for name,arms,tasks in schedule for t in tasks]
        self.pilots = {tuple(t) for name,arms,tasks in schedule if name.endswith('pilot') for t in tasks}
        self.groups = {a:[t for t in self.order if t[0]==a] for group in BATCHES for a in group}
        check(len(self.order)==len(set(self.order))==1079 and len(self.pilots)==35 and
              all(len(v)==(29 if a=='C' else 150) for a,v in self.groups.items()),'incomplete schedule')
        self.state = {t:outcome(t) for t in self.order}
        self.audit = {}
        self.passed = set()
        self.assignment = {}
        self.retry_at = {}
        self.enabled = True

    def next(self,lane,has_reader):
        check(lane not in self.assignment,'second assignment')
        if not self.enabled:
            return None
        now = time.monotonic()
        for t in self.order:
            arm,eid = t
            if self.state[t]!='ready' or self.retry_at.get(t,0)>now:
                continue
            # C uses only the prior public review. It can use a single spare
            # navigation card during RxR, without adding any traffic to its MDW.
            if arm!='C' and (not has_reader or (t not in self.pilots and (arm,False) not in self.passed)):
                continue
            self.state[t] = 'active'
            self.assignment[lane] = t
            return t
        return False

    def release(self,lane):
        t = self.assignment.pop(lane,None)
        if t is not None:
            self.state[t] = outcome(t)
            if self.state[t]=='ready':
                self.retry_at[t] = time.monotonic()+5
        return t

    def advance(self,executor):
        for key,future in list(self.audit.items()):
            if future.done():
                n = future.result()
                del self.audit[key]
                self.passed.add(key)
                print(utc(),'accepted',key,n,flush=True)
        for a,tasks in self.groups.items():
            final = a=='C' or (a,False) in self.passed
            key = a,final
            if key in self.audit or key in self.passed:
                continue
            subset = tasks if final else tasks[:5]
            if all(self.state[t]=='scored' for t in subset):
                self.audit[key] = executor.submit(verify,a,final)

    def state_report(self):
        return dict(scored={a:sum(self.state[t]=='scored' for t in tasks) for a,tasks in self.groups.items()},
                    review=[t for t,v in self.state.items() if v=='review'],
                    in_flight=dict(self.assignment),
                    pilots=sorted(a for a,f in self.passed if not f),
                    accepted=sorted(a for a,f in self.passed if f))

    def waiting_for_review(self):
        if self.assignment or self.audit or 'review' not in self.state.values():
            return False
        return not any(s=='ready' and (t in self.pilots or t[0]=='C' or (t[0],False) in self.passed)
                       for t,s in self.state.items())


class DynamicPool(ApiBroker):
    """The same authenticated broker controls all newly dispatched work.

    An old live owner has at most 10 worlds. Until it drains, this broker admits
    at most five recovery calls, including the inherited throttling ramp.
    """
    def __init__(self,root,secret,work):
        super().__init__(root,secret=secret,cap=15)
        self.work = work
        self.navs,self.readers,self.using = {},{},{}
        self.limit = broker.MAX_CODEX = 5
        self.closed = False

    def drained(self):
        with self.cv:
            if broker.MAX_CODEX!=15:
                broker.MAX_CODEX = 15
                if not self.throttled:
                    self.limit = 15
                self.cv.notify_all()

    def add(self,navs,readers):
        # Maintain just one FIFO of idle resident models. The session stays on
        # its own GPU up to a real handback. Held false-alarm sessions never move.
        added = []
        with self.cv:
            self.readers.update(readers)
            for tag,info in navs.items():
                if tag in self.navs:
                    check(self.navs[tag]['nav_pid']==info['nav_pid'],'resident identity changed')
                    continue
                self.navs[tag] = info
                lanes = self.join(tag,'asenavln')
                limit = 2 if info['gpu']==1 and info.get('borrowed') else 4
                # Unused slots on the memory-constrained card must not prevent
                # the fourth resident from getting its full allocation.
                self.lanes[tag] = lanes[:limit]
                added.extend(self.lanes[tag])
            self.cv.notify_all()
        return added

    def runtime(self,tag):
        with self.cv:
            return self.navs[tag]['runtime']

    def pull(self,lane):
        with self.cv:
            self._group(lane)
            if self.closed:
                return None
            t = self.work.next(lane,bool(self.readers))
            if not t:
                return t
            reader = None
            if t[0]!='C':
                counts = Counter(self.using.values())
                # Readers are independent of navigation. Each has one serialized
                # MDW pipe. Bind a whole episode to the same reader.
                tag = lane.rsplit('.',1)[0]
                picked = min(self.readers,key=lambda k:(counts[k],k!=tag,k))
                self.using[lane] = picked
                r = self.readers[picked]
                reader = (picked,r['runtime'],r['qwen_gpu'])
            return t,reader

    def settled(self,lane):
        with self.cv:
            check(lane not in self.leases.values() and lane not in self.active,'live lease on return')
            self.using.pop(lane,None)
            self.work.release(lane)
            self.cv.notify_all()

    def disconnected(self,lane):
        with self.cv:
            self._forget(lane)
            self.using.pop(lane,None)
            self.work.release(lane)
            self.cv.notify_all()

    def finish(self):
        with self.cv:
            self.closed = True
            self.work.enabled = False
            self.cv.notify_all()
