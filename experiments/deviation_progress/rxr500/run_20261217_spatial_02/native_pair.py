"""Reuse the unmodified native capture and RGB export paths under an isolated output root."""
import sys, subprocess
from reserve import ref,PLAN,OUT,HERE,sha,read,PRIOR
sys.path.insert(0,str(PRIOR))
import capture
import recordings


def configure():
    plan=read(PLAN)
    assert plan['sources'][str((HERE/'native_pair.py').relative_to(ref.ROOT))]==sha(HERE/'native_pair.py')
    assert plan['capture_hashes']==ref.capture_sources() and plan['guide_sha']==sha(ref.GUIDE)
    assert capture.__file__==str(PRIOR/"capture.py") and capture.OUT in (ref.OUT,OUT)
    capture.SAMPLE=recordings.SAMPLE=PLAN
    capture.OUT=recordings.OUT=OUT
    recordings.HERE=HERE
    return plan


def start(expert,card):
    configure()
    query=['nvidia-smi','-i',card,'--format=csv,noheader,nounits']
    free,util=map(int,subprocess.check_output(query+['--query-gpu=memory.free,utilization.gpu'],text=True).split(','))
    if free<25000 or util>5 or subprocess.check_output(query+['--query-compute-apps=pid'],text=True).strip():
        raise RuntimeError('Requested GPU busy')
    capture.collect(expert,card)


if __name__=='__main__':
    if sys.argv[1]=='export':
        configure()
        recordings.test()
    else:
        start(*sys.argv[1:])
