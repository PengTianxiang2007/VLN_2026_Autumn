"""One real terminal navigation trajectory for pairing when a saved baseline is missing."""
from time import perf_counter
from scripts.evo_replay import ACTIONS


def native_trial(world,expert):
    start=perf_counter()
    world.reset()
    session=expert.open(world.instruction,[],None)
    actions=[]
    calls=0
    try:
        while not world.done:
            plan=session.propose(world.obs,len(actions))
            calls+=int(plan['generated'])
            act=plan['actions'][0]
            actions.append(act[0].upper())
            world.step(ACTIONS.index(act))
        assert 0<len(actions)<=500
        return dict(world.score(),mode='native',seed=world.seed,budget=500,expert=expert.name,
                    instruction=world.instruction,actions=''.join(actions),steps=len(actions),
                    calls=calls,seconds=perf_counter()-start)
    finally:session.close()
