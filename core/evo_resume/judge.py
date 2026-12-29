"""Request a score for exactly one unexecuted chunk. Keep child lifetime inside the GPU reservation."""
import json
import math
import os
from pathlib import Path
import select
import subprocess
from time import perf_counter
from core.evo_recovery import ACTIONS

ROOT=Path(__file__).resolve().parents[2]
ADAPTER=ROOT/'experiments/deviation_progress/opennav100/run_20261215_moon_mia_01'


class FrozenJudge:
    def __init__(self,log):
        self.log=log
        self.peak=0

    def __enter__(self):
        env=dict(os.environ,PYTHONPATH='',PYTHONUNBUFFERED='1')
        child=['bash','-ec','source "$1"/env.sh; exec "$JUDGE_PY" -Bu "$2"',
               'evo-moon',str(ADAPTER),str(ROOT/'scripts/evo_moon.py')]
        with self.log.open('xb') as dest:
            self.proc=subprocess.Popen(child,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                     stderr=dest,cwd=ROOT,env=env,text=True,bufsize=1)
        try:
            self.info=self._read(900)
            assert self.info['uuid']==os.environ['CUDA_VISIBLE_DEVICES'] and self.info['tau']==2.54
            self.tau=self.info['tau']
            return self
        except BaseException:
            self.__exit__(None,None,None)
            raise

    def _read(self,timeout):
        if not select.select([self.proc.stdout],[],[],timeout)[0]:raise TimeoutError('Judge timed out')
        line=self.proc.stdout.readline()
        if not line:raise RuntimeError('Judge exited. Check '+str(self.log))
        return json.loads(line)

    def __exit__(self,*err):
        p=self.proc
        try:
            if not p.stdin.closed:p.stdin.close()
        finally:
            try:p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.terminate()
                try:p.wait(timeout=10)
                except subprocess.TimeoutExpired:p.kill();p.wait()
            p.stdout.close()
        if not err[0] and p.returncode!=0:raise RuntimeError(f'Judge exit {p.returncode}')

    def check(self,trace,actions,plan,checks,job='monitor'):
        assert len(actions)==trace.frame and plan['generated'] and 'stop' not in plan['actions']
        seq=[ACTIONS.index(a) for a in actions]
        block=[ACTIONS.index(a) for a in plan['actions']]
        req=dict(rgb=str(trace.root/'rgb'),actions=seq,plan=block,instruction=plan['instruction'])
        before=perf_counter()
        self.proc.stdin.write(json.dumps(req,ensure_ascii=False)+'\n')
        self.proc.stdin.flush()
        row=self._read(150)
        frames=row['frames']
        t=trace.frame
        assert 1<=len(frames)<=9 and min(frames)>=0 and max(frames)==t and math.isfinite(row['score'])
        self.peak=max(self.peak,row['peak_mib'])
        recent=[q['score'] for q in checks[-2:]]+[row['score']]
        risk=sum(recent)/len(recent)
        info=dict(t=t,score=row['score'],risk=risk,alarm=risk>self.tau,proposal=block,frames=frames)
        trace.event('inference',frame=t,job=job,frames=frames,elapsed=perf_counter()-before,
                    data={'recent':seq[-12:],'plan':block},answer=info)
        checks.append(info)
        return info['alarm']
