"""Exercise the live episode loop on a CPU double with an initial STOP alarm."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import run
sys.path.insert(0, str(run.ROOT/'tests'))
from test_m192_recovery import World, Expert, Responses, cfg

def exercise(option):
    def agent(folder,prompt,specs,call,done,**kwargs):
        assert (kwargs['model'],kwargs['effort'])==('gpt-6.2-sol','high')
        state,images=call('observe',dict(frames=[]))
        assert images and state['frame']==3 and state['pending_A']==['stop']
        assert call('memory',{})[0]['memory']['temporal'][-1]['alarm']
        old=call('probe',dict(instruction=''))[0]['choice']
        if option=='E':
            state,_=call('move',dict(frame=3,actions='R',expect='door'))
            assert state['frame']==4 and state['pending_A'] is None
            try:
                call('handoff',dict(frame=4,choice=old,target='door',reason='door',evidence=4))
            except ValueError:
                pass
            else:
                raise AssertionError('stale probe accepted')
        new=call('probe',dict(instruction='Next door. Stop.'))[0]['choice']
        call('handoff',dict(frame=state['frame'],choice='A' if option=='A' else new,
                            evidence=state['frame'],target='door',reason='door'))
        assert done()
    with TemporaryDirectory() as tmp, patch.object(run,'run_codex',agent):
        world=World()
        result=run.SolEpisode(Path(tmp),world,Expert(),Responses([]),None,cfg(max_interventions=3)).run()
        assert result['decisions'][0]['option']==option
        assert world.actions==dict(A=[1,1,1,0],C=[1,1,1,1,0],E=[1,1,1,3,1,0])[option]
        print(option,world.actions,result['takeovers'])

for option in ['A','C','E']:
    exercise(option)
