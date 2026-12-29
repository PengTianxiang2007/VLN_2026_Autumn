"""A cold session steers. Its first non-turn is a proposal, never executed by this controller."""


def leading(actions,left):
    if not 1<=left<=500:raise ValueError(left)
    result=''
    for a in actions:
        if len(result)>=min(left-1,12):break
        if a in ('F','S'):break
        if a not in ('L','R'):raise ValueError(a)
        result+=a
    return result


def yaw(seq):
    return (seq.count('L')-seq.count('R'))%24


def gap(seq,reference):
    return 15*abs((yaw(seq)-yaw(reference)+12)%24-12)


def intervene(world,expert,t):
    """Only the live expert is consulted. No target orientation or future input."""
    from core.evo_recovery import ACTIONS
    turns=[]
    boundary='limit'
    calls=0
    with expert.isolate():
        n=expert.open(world.instruction,[],None)
        try:
            while len(turns)<min(12,499-t):
                proposal=n.propose(world.obs,t+len(turns))
                calls+=int(proposal['generated'])
                a=ACTIONS.index(proposal['actions'][0])
                if a not in (2,3):
                    boundary='SFLR'[a]
                    break
                world.step(a)
                assert not world.done
                turns.append('SFLR'[a])
        finally:n.close()
    return ''.join(turns),boundary,calls
