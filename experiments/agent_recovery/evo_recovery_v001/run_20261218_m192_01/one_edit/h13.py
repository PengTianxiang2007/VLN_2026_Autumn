"""H9 guard. Defer a first unedited in-motion restart to the STOP review."""
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[4]))
spec=spec_from_file_location('core.evo_recovery.h9',HERE.parent/'h9_control.py')
base=module_from_spec(spec)
sys.modules[spec.name]=base
spec.loader.exec_module(base)

def defer(first, moving, choice):
    return first and moving and choice=='B'

class Recovery(base.Recovery):
    waiting=False
    def lock(self,plan,reviews):
        if self.waiting and plan['actions'][0]!='stop':
            frames=self.monitor.memory['temporal'][-1]['views']
            self.trace.event('locked',frame=self.trace.frame,target=None,release=True,
                             frames=frames,reason='defer_unchanged_restart')
            return dict(release=True,target=None,evidence=frames,support=[])
        self.waiting=False
        return super().lock(plan,reviews)

    def choose(self,plan,reviews,target,moves,draft,proposals):
        option=super().choose(plan,reviews,target,moves,draft,proposals)
        if defer(not moves and not self.monitor.memory['handoffs'],plan['actions'][0]!='stop',option):
            self.waiting=True
            self.trace.event('defer_restart',frame=self.trace.frame)
            return 'A'
        return option

class RecoveryEpisode(base.RecoveryEpisode):
    version='M192-H13'
    def _monitor(self,restored=None):
        self.monitor=base.LiveMonitor(self.trace,self.world.instruction,self.local)
        self.control=Recovery(self.monitor,self.local,self.expert,self.cfg.max_moves)

if __name__=='__main__':
    from scripts.run_m192_recovery import main
    main(None,RecoveryEpisode)
