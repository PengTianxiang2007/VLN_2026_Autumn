"""Run a first portion of the same OpenNav JSON pass on a dedicated free replica."""
import sys
from pathlib import Path

import development
from cohorts import OUT, read, now, sha, once
import local_server


def start(slot, limit):
    # A separate set of ports keeps this replica out of the streaming E workers.
    record = local_server.checked(slot)
    busy = read(OUT/'ports.json')
    assert slot not in busy and not any(':'+record['port']+'/' in url for url in busy.values())
    assert 0 < limit < 200
    panel = development.evaluate_profiles.verify()
    cases = development.examples('dev')[0]
    subset = sorted(cases, key=lambda k:-len(cases[k]['actions']))[:limit]
    target = development.WORK
    target.mkdir(parents=True, exist_ok=True)
    local_server.PORTS = target/'ports.json'
    if not local_server.PORTS.exists():
        once(local_server.PORTS, {})
    if slot not in read(local_server.PORTS):
        local_server.attach(slot)
    assert set(read(local_server.PORTS))=={slot}
    details = target/'first_pass.json'
    if not details.exists():
        once(details, dict(start=now(),keys=subset,slot=slot,gpu=record['card'],
                           policy=sha(development.HERE.parent/'frozen.json'),
                           source=sha(Path(__file__))))
    assert read(details)['keys']==subset
    development.OUT=target
    development.run('json_pass', {k:cases[k] for k in subset}, panel)


if __name__=='__main__':
    start(sys.argv[1], int(sys.argv[2]))
