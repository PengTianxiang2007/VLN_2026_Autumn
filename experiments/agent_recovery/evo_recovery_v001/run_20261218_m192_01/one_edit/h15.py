"""Combine the two non-overlapping changes to the H9 decision."""
import h13,h14
class RecoveryEpisode(h14.RecoveryEpisode):
    version='M192-H15'
    def _monitor(self,restored=None):
        super()._monitor(restored)
        self.control=h13.Recovery(self.monitor,self._record,self.expert,self.cfg.max_moves)

if __name__=='__main__':
    from scripts.run_m192_recovery import main
    main(None,RecoveryEpisode)
