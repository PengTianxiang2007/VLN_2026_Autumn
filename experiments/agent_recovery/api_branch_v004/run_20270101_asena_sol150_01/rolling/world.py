"""One Habitat environment per lane, kept across blocks and arms."""
import os
from pathlib import Path
import sys
import time

from common import OUT, config, read, check, protocol
import client
import service
import transport
from core.evo_recovery.habitat import cohort
from scripts import v3b_api_pool
from scripts.v3b_pool import sessions, broker


class Navigation(sessions.Navigation):
    def lookup(self,tag):
        # The shared pool may assign a model owned by another RPC directory.
        return broker.connect(Path(self.broker.runtime(tag)),tag)


def no_monitor(*args,**kwargs):
    raise RuntimeError('C must not call the online supervisor')


def main(lane,parent):
    check(os.getppid()==parent,'dispatcher lost')
    service.OUT = OUT
    with service.watch(parent,lambda:False):
        import habitat
        transport.install()
        from core import v3b_responses
        check((v3b_responses.MODEL,v3b_responses.EFFORT)==('gpt-6.2-sol','high'),'external model changed')
        sessions.Navigation = Navigation
        v3b_api_pool.configure(15)
        directory = Path(os.environ['V3B_POOL_RUNTIME'])
        pool = broker.connect(directory,'broker')
        tag = lane.rsplit('.',1)[0]
        cfg = config(read(OUT/'launch.json')['ids'])
        prompts = protocol()['navigation_prompts']
        settings,dataset = cohort(cfg)
        lookup = {str(e.episode_id):e for e in dataset.episodes}
        mdw = {}
        with habitat.Env(config=settings,dataset=dataset) as env:
            while not client.stopped():
                item = pool.pull(lane)
                if item is None:
                    return
                if item is False:
                    time.sleep(1)
                    continue
                (arm,eid),reader = item
                q,local = None,no_monitor
                if reader is not None:
                    key,path,q = reader
                    if key not in mdw:
                        mdw[key] = sessions.reader(broker.connect(Path(path),key))
                    local = mdw[key]
                client.score(env,lookup[eid],cfg,arm,eid,tag,lane,q,pool,directory,local,prompts)
                pool.settled(lane)


if __name__=='__main__':
    main(sys.argv[1],int(sys.argv[2]))
