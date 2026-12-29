"""Execute and formally score one isolated W0 screen or one RSI episode."""
import functools
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

from prepare import BASE, HERE, OUT, ROOT, read, save

sys.path[:0] = [str(BASE/"envs/runtime/rxr-rsi-deps"), str(ROOT/"scripts"), str(ROOT)]
from core.paths import model_root, resource_root
from codex_agent import BINARY, MODEL, EFFORT, now
from navigation_policy import load_policy
from rounds import bank_hash, control, finalize, verify, version


def run(stage, case, gpu, slot):
    import run_rxr_recovery_harness as harness
    row = read(HERE / "cohort_plan.json")["cases"][case]
    rd = OUT/stage
    folder = rd/case
    folder.mkdir(exist_ok=True, parents=True)
    if (folder/"score.json").exists():
        verify(row, read(folder/"score.json"))
        return
    previous = sorted(folder.glob("attempt_*"))
    for old in previous:
        if (old/"result.json").is_file():
            finalize(folder,old,row)
            return
        if not (old/"error.json").exists() and not (old/"interrupted.json").exists():
            save(old/"interrupted.json",dict(detected=now(),reason="Prior worker ended before scoring"))
    attempt = folder/f"attempt_{len(previous)+1:03d}"
    attempt.mkdir()
    number = 0 if stage=="screen" else int(stage.split("_")[1])
    v = max(0,number-1)
    bank = version(v)
    lane = OUT/f"slot_{slot}.json"
    def mark(phase):
        save(lane,dict(phase=phase, pid=os.getpid(), gpu=gpu, slot=slot, stage=stage, case=case, attempt=attempt.name, updated=now()))
    try:
        from prepare import digest
        for name, h in read(OUT/"input_hashes"/(case+".json")).items():
            if digest(OUT/"inputs"/case/name) != h:
                raise RuntimeError("Frozen input differs: "+case)
        rev = read(bank/"revision.json")["sha256"]
        if bank_hash(bank/"files") != rev:
            raise RuntimeError("Memory files differ from published bank")
        work = attempt/"workspace"
        shutil.copytree(bank/"files",work)
        save(attempt/"bank.json",dict(round=number,version=v,sha256=rev,screen=(stage=="screen")))
        cwd = OUT/f"native_work_{gpu}_{slot}"
        (cwd/"google").mkdir(parents=True,exist_ok=True)
        for link,target in [(cwd/"data",model_root("streamvln")/"data"),
                            (cwd/"google/siglip-so400m-patch14-384",resource_root()/"models/siglip-so400m-patch14-384")]:
            if not link.exists():
                link.symlink_to(target,target_is_directory=True)
        os.chdir(cwd)
        mark("loading_streamvln")
        policy = load_policy(0,100)
        mark("running")
        cfg = OUT/f"supervision_{slot}"/"config.json"
        args = SimpleNamespace(case=OUT/"inputs"/case,output=attempt,gpu=gpu,model=MODEL,effort=EFFORT,
                               handoff_supervision=cfg,keep_streamvln=False,resume_first_handoff=None,
                               responses_endpoint=None,resident_policy=policy,codex_launcher=str(BINARY),
                               handoff_controller=functools.partial(control,work=work))
        harness.run(args,None)
        finalize(folder,attempt,row)
        mark("scored")
    except Exception as exc:
        save(attempt/"error.json",dict(at=now(),type=type(exc).__name__,message=str(exc)))
        mark("technical_interruption")
        raise


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
