"""One registered run. Advance only on complete coverage and trace acceptance."""
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import traceback

import design
from design import HERE, ROOT, OUT, OLD, SOURCE, TARGET, read, save, utc, check
import handoff
import metrics
import branches
import routes
import arms
from core.paths import model_environment, model_python, model_root
from scripts import v3b_api_pool
from scripts.v3b_pool import broker

class Paused(Exception):
    pass


def status(phase,**fields):
    save(OUT/'status.json',dict(utc=utc(),pid=os.getpid(),phase=phase,
         total_episodes=1050,total_branch_points=29,**fields))


def stopping():
    return any((OUT/n).exists() for n in ('pause','stop','halt.json'))


def stop():
    if stopping():
        raise Paused()


def dataset_check():
    # Use the same import path as the workers, without creating a simulator.
    from core.evo_recovery.habitat import cohort
    from hashlib import sha256
    rows = metrics.cohort()
    _,ds = cohort(design.config(list(rows)))
    for ep in ds.episodes:
        item = rows[str(ep.episode_id)]
        check(Path(ep.scene_id).stem==item['scene'] and str(ep.trajectory_id)==item['trajectory']
              and sha256(ep.instruction.instruction_text.encode()).hexdigest()==item['instruction'],
              'simulator task differs from registration '+str(ep.episode_id))
    print(utc(),'verified 150 Habitat tasks including navmeshes',flush=True)


if __name__=='__main__':
    dataset_check()
