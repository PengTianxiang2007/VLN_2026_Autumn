"""One alarm, a physical correction if feasible, and one frozen choice of input."""
from contextlib import closing
from hashlib import sha256
from time import perf_counter

from core.evo_continuation.reentry import letters
from core.evo_handback import Decision, decide, validate
from core.evo_handoff.stream import sample_before
from core.evo_recovery import ACTIONS
from core.evo_resume.agent import Resume
from core.evo_resume.anchor import select
from core.evo_turnback.arc import stop_turn


def correction(anchor):
    """If possible, stop turning before the camera faces the alarm site."""
    return stop_turn(letters(anchor['actions']), 90) if anchor else ''


class EvoRecoveryNav(Resume):
    """The expert and judge stay resident. Instantiate once per episode."""

    def _return(self, plan):
        from PIL import Image
        t = self.trace.frame
        h = t + len(plan)
        slots = set(sample_before(h)) if plan else set()
        rgb = {}
        for i in slots:
            if i <= t:
                with Image.open(self.trace.image(i)) as im:
                    rgb[i] = im.convert('RGB')
        executed = []
        prefix = self.trace.prefix.copy()
        for i, command in enumerate(plan, start=t+1):
            a = 'SFLR'.index(command)
            self.world.step(a)
            if self.world.done or i >= self.trace.budget:
                raise RuntimeError('External control exhausted the episode')
            frame = self.world.image()
            prefix.update(bytes([a]))
            prefix.update(frame.tobytes())
            executed.append(command)
            if i in slots:
                rgb[i] = frame
        assert rgb.keys() == slots
        return ''.join(executed), rgb, prefix.hexdigest()

    def _input(self, decision, rgb):
        return decision, decision.arm, lambda i: (i, rgb[i])

    def _continue(self, bank, plan, commit=None):
        begin = perf_counter()
        done, rgb, prefix = self._return(plan)
        h = self.trace.frame + len(done)
        d = (decide(bank, frame=h, correction=done) if done
             else Decision(h, 'in_place', 0, 'original', ()))
        if commit:
            commit(dict(frame=h, correction=done, sector=d.sector, angle=d.angle,
                        arm=d.arm, slots=list(d.slots), start_hash=prefix))
        depth = sha256(self.world.obs['depth'].tobytes()).hexdigest()
        view = sha256(self.world.image().tobytes()).hexdigest()
        actual, label, lookup = self._input(d, rgb)
        addresses, hashes = [], []
        def fetch(i):
            j, image = lookup(i)
            addresses.append(j)
            hashes.append(sha256(image.tobytes()).hexdigest())
            return image
        with actual.resume(self.expert, self.world.instruction, self.world.obs, fetch) as (session, p):
            rgb.clear()
            first = p['actions'][:]
            slots = p['frames'][:-1]
            steps, calls = [], 0
            while not self.world.done:
                calls += int(p['generated'])
                action = p['actions'][0]
                self.world.step(ACTIONS.index(action))
                steps.append(action)
                if not self.world.done:
                    p = session.propose(self.world.obs, h + len(steps))
            score = self.world.score()
            elapsed = perf_counter() - begin
        actions = letters(self.actions) + done + letters(steps)
        assert h < len(actions) <= self.trace.budget
        return dict(score, actions=actions, steps=len(actions), moves=len(done), handback=h,
                    start_hash=prefix, rgb=view, depth=depth, sector=d.sector, angle=d.angle,
                    selected=d.arm, executed_input=label, slots=slots, source_frames=addresses,
                    source_hashes=hashes, initial=first, calls=calls, elapsed=elapsed)

    def run(self, bank, *, commit=None):
        """The decision at h uses only commanded motion, the current clock and eight counts."""
        validate(bank)
        self.world.reset()
        self.trace.observe(self.world.image())
        text = self.world.instruction
        with closing(self.expert.open(text, [], None)) as native:
            pending = self._pause(native)
            start = perf_counter()
        del native
        t = self.trace.frame
        record = dict(seed=self.world.seed, instruction=text, t=t, prefix_actions=letters(self.actions),
                      prefix=self.trace.prefix.hexdigest(), checks=self.checks, alarm=pending is not None,
                      monitor_seconds=sum(d for _, d in self.trace.calls), prefix_calls=self.expert_calls,
                      prefix_seconds=start-self.trace.start)
        if not pending:
            q = dict(self.world.score(), actions=record['prefix_actions'], steps=t, moves=0,
                     handback=None, selected='native', executed_input='native',
                     source_frames=[], source_hashes=[], calls=0, elapsed=0., slots=[])
            return dict(record, b=None, rewind='', plan='', live=q, takeover_seconds=None)
        anchor = select(self.trace, self.actions, self.checks)
        plan = correction(anchor)
        self.depth = sha256(self.world.obs['depth'].tobytes()).hexdigest()
        with self.expert.isolate():
            q = self._continue(bank, plan, commit)
        return dict(record, b=anchor['frame'] if anchor else None, pending=pending['actions'],
                    rewind=letters(anchor['actions']) if anchor else '', plan=plan, live=q,
                    takeover_seconds=perf_counter()-start)
