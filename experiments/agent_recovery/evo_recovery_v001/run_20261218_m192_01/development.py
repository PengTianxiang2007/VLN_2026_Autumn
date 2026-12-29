"""Development-only replay of matched Qwen requests in a real single-trajectory evaluation."""
from replay import Reuse, HERE
from scripts.run_m192_recovery import main
import os
from importlib.util import spec_from_file_location, module_from_spec
import sys
from core.evo_recovery.m192_control import RecoveryEpisode
from core.evo_recovery.m192_online import LiveMonitor


class ResetOnly(RecoveryEpisode):
    """Ablation: restart on the first warning, with unchanged text and current view."""
    version = 'M192-reset'

    def _monitor(self, restored=None):
        if self.cfg.max_interventions != 1 or self.cfg.max_moves:
            raise ValueError('The reset-only comparator permits one restart and no actions')
        self.monitor = LiveMonitor(self.trace, self.world.instruction, self.local)
        self.control = self

    def lock(self, plan, reviews):
        return dict(release=False, target=None, evidence=reviews[-1]['views'], support=[])

    def draft(self, plan, reviews, target, moves):
        return dict(options={'B':dict(instruction=plan['instruction'], history=[])}, requested=['B'])

    def choose(self, *args):
        return 'B'


def controller():
    if os.getenv('M192_RESET')=='1':
        return ResetOnly
    trial=os.getenv('M192_TRIAL')
    if not trial:
        return RecoveryEpisode
    if trial not in ('h5','h6','h7','h8','h9','h10','hidden','contrast'):
        raise ValueError('Unknown development variant')
    spec=spec_from_file_location('core.evo_recovery.'+trial, HERE/(trial+'_control.py'))
    mod=module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod.RecoveryEpisode


if __name__=='__main__':
    allowed=set((HERE/'pilot.txt').read_text().split()+(HERE/'expand.txt').read_text().split())
    ids=[]
    for x in sys.argv[sys.argv.index('--ids')+1:]:
        if x.startswith('--'):
            break
        ids.append(x)
    if not ids or not set(ids) <= allowed:
        raise ValueError('No reuse on confirmation or external samples')
    main(None if os.getenv('M192_FRESH')=='1' else Reuse, controller())
