"""One pre-STOP handoff. The environment is scored only after commitment and execution."""
from contextlib import ExitStack
import hashlib
import random
from time import perf_counter
from policy import decide,feedback
from core.evo_recovery import ACTIONS
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_continuation.episode import hash_json
from core.evo_continuation.reentry import letters


def frame(digest,world,code):
    im=world.image()
    digest.update(bytes([code]))
    digest.update(im.tobytes())
    return im


def point(world,digest):
    from habitat_sim.utils.common import quat_to_coeffs
    state=world.env.sim.get_agent_state()
    return dict(rgb=digest.hexdigest(),depth=hashlib.sha256(world.obs['depth'].tobytes()).hexdigest(),
                xyz=state.position.tolist(),rotation=quat_to_coeffs(state.rotation).tolist())


def replay(world,cmd,proof):
    """Evaluation only. Stop just before the pending STOP."""
    digest=hashlib.sha256()
    world.reset()
    im=frame(digest,world,255)
    history=[]
    for step in cmd:
        a='SFLR'.index(step)
        assert a>0
        history.append(im)
        world.step(a)
        assert not world.done
        im=frame(digest,world,a)
    assert point(world,digest)==proof
    return history


def inspect(world,expert,history,stack):
    t=len(history)
    indices=sample_before(t)
    slots=[(i,history[i]) for i in indices]
    session=WithHistory(expert,world.instruction,t,slots)
    stack.callback(session.close)
    # A single ordinary session, with no RNG rewind between its first two proposals.
    p=session.propose(world.obs,t)
    assert p['generated'] and p['frames']==indices+[t]
    return session,p


def finish(world,prefix,choice,session=None,p=None):
    start=perf_counter()
    calls=0
    actions=list(prefix)
    if choice=='stop':
        world.step(0)
        actions.append('S')
    else:
        assert choice=='continue' and p and p['actions'][0]!='stop'
        while not world.done:
            cmd=p['actions'][0]
            actions.append(cmd[0].upper())
            world.step(ACTIONS.index(cmd))
            if not world.done:
                p=session.propose(world.obs,len(actions))
                calls+=int(p['generated'])
    assert world.done and len(actions)<=500 and (len(actions)==500 or actions[-1]=='S')
    score=world.score()
    return dict(score,actions=''.join(actions),steps=len(actions),extra_calls=calls,seconds=perf_counter()-start)


def run(world,expert,bank,flip,commit,*,training,send=None):
    assert training or not flip
    start=perf_counter()
    world.reset()
    text=world.instruction
    h=hashlib.sha256()
    im=frame(h,world,255)
    history=[]
    actions=[]
    calls=0
    issued=None
    issued_block=None
    with ExitStack() as stack:
        original=expert.open(text,[],None)
        stack.callback(original.close)
        while not world.done:
            t=len(actions)
            p=original.propose(world.obs,t)
            if p['generated']:
                calls+=1
                issued=t
                issued_block=letters(p['actions'])
            cmd=p['actions'][0]
            if cmd=='stop':break
            history.append(im)
            actions.append(cmd[0].upper())
            world.step(ACTIONS.index(cmd))
            im=frame(h,world,ACTIONS.index(cmd))
        t=len(actions)
        paused=perf_counter()
        prefix=''.join(actions)
        assert len(history)==t
        terminated=world.done
        reason='cap' if terminated else ('no_history' if not t else 'no_budget' if t>=499 else
                    'unparseable' if p['stop_source']!='native' else 'checked')
        context=None if terminated else ('current' if issued==t else 'queued')
        proof=point(world,h)
        rng=random.getstate()
        s,q=None,None
        if reason=='checked':
            s,q=inspect(world,expert,history,stack)
        checked=q is not None
        disagree=bool(checked and q['actions'][0]!='stop')
        choice=decide(bank,context,disagree,flip)
        lock=dict(prefix=prefix,t=t,context=context,reason=reason,issued=issued,flip=flip,
                  original_block=issued_block,stop_source=None if terminated else p['stop_source'],
                  probe=letters(q['actions']) if q else None,probe_source=q.get('stop_source') if q else None,
                  slots=sample_before(t) if checked else [],disagree=disagree,choice=choice,
                  observation=proof,random=hash_json(rng),policy=hash_json(bank),calls=calls)
        commit(lock)
        check_seconds=perf_counter()-paused
        result=(dict(world.score(),actions=prefix,steps=t,extra_calls=0,seconds=0.)
                if terminated else finish(world,prefix,choice,s,q))
        elapsed=perf_counter()-paused
        own=perf_counter()-start
        if training:send(feedback(lock,result['success']))
    # The selected observation is already final. Only now allow diagnostics.
    outcomes={choice:result}
    reset_seconds=0.
    extra_probe=0
    if not training and disagree:
        other='stop' if choice=='continue' else 'continue'
        prior=perf_counter()
        with expert.isolate(), ExitStack() as extra:
            reconstructed=replay(world,prefix,proof)
            # Restore prompt state after deterministic replay, never before a live decision.
            random.setstate(rng)
            assert hash_json(random.getstate())==lock['random']
            s,q=inspect(world,expert,reconstructed,extra)
            extra_probe=1
            assert letters(q['actions'])==lock['probe'] and q.get('stop_source')==lock['probe_source']
            reset_seconds=perf_counter()-prior
            outcomes[other]=finish(world,prefix,other,s,q)
    return dict(lock=lock,instruction=text,outcomes=outcomes,training=training,live_seconds=own,
                inspect_seconds=check_seconds,after_pause=elapsed,control_reset_seconds=reset_seconds,
                calls=calls+int(checked)+result['extra_calls'],control_probe=extra_probe,
                measured=perf_counter()-start)


def reference(world,record):
    """Acquire the original terminal outcome on training trajectories only after G4."""
    start=perf_counter()
    assert record['training']
    lock=record['lock']
    assert lock['choice']=='continue' and lock['disagree']
    replay(world,lock['prefix'],lock['observation'])
    return dict(finish(world,lock['prefix'],'stop'),total_seconds=perf_counter()-start)
