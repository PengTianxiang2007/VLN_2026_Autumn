"""Attach an independent evaluation queue using the existing worker's model and simulator handles."""
import json
import sys
from pathlib import Path

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from full import worker, now
from core.evo_recovery.memory import save

MODEL,EFFORT='gpt-6.2-sol','high'


class SolEpisode:
    # The legacy shell accepts numbered controllers only. This is an administrative entry:
    # no observation is made and no development episode is scored by this adapter.
    version='dispatch-OpenNav100-frozen-V2'

    def __init__(self,folder,world,expert,reader,unused,settings):
        self.batch=folder.parent
        self.args=world.env,expert,reader

    def run(self):
        job=json.loads((self.batch/'launch.json').read_text())
        gpu=job['gpu']
        assert job['version']==f'sol9{gpu}' and job['policy']==self.version
        save(self.batch/'dispatch.json',dict(utc=now(),evaluation=here.name,development_episodes_executed=0))
        worker(gpu,*self.args,job['service'])
        save(self.batch.parent/'early_stop.json',dict(reason='dispatch_complete',utc=now(),evaluation=here.name))
