"""Schedule the original standalone Astra harness on the two Codex timing cases."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import select
import shutil
import signal
from statistics import mean
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
CODEX = OUT.with_name("run_20261203_codex_astra_xhigh_low_serial2_01")
PAST = OUT.with_name("run_20261203_direct_astra_xhigh20_01")
RUNTIME = OUT / "source"
RUNNER = "run_rxr_recovery_harness.py"
KEY_FILE = ROOT / ".env.astra-cf-recovery"
CONFIG = "vln_rxr.yaml"
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
from core.paths import model_environment, model_python, model_root
from evaluate import check_gpu


def read(path):
    return json.loads(path.read_bytes())


def save(path, payload):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def submit():
    paired = read(CODEX / "manifest.json")
    expected = {}
    for case, row in paired["cases"].items():
        prev = PAST / "full" / case
        attempt = read(prev / "score.json")["attempt"]
        d = prev / f"attempt_{attempt:02d}"
        run = read(d / "manifest.json")
        assert (run["episode_id"], run["seed"], run["budget"], run["handoff"]) == (
            row["episode_id"], paired["seed"], paired["budget"], row["handoff_frame"])
        assert run["model"] == paired["model"]
        for name, sha in row["sha256"].items():
            assert run["source_sha256"][name] == sha == digest(CODEX / "inputs" / case / name)
        versions = {name: run["source_sha256"][name]
                    for name in (RUNNER, "recovery_harness.py", "recovery_responses.py", CONFIG)}
        if expected:
            assert versions == expected and run["endpoint"] == endpoint
        expected, endpoint, source = versions, run["endpoint"], d / "source"
    if KEY_FILE.stat().st_mode & 0o077:
        raise PermissionError("The Astra key file must be private.")
    RUNTIME.mkdir(parents=True, exist_ok=False)
    for name, sha in expected.items():
        shutil.copyfile(source / name, RUNTIME / name)
        assert digest(RUNTIME / name) == sha
    shutil.copytree(CODEX / "inputs", OUT / "inputs")
    shutil.copyfile(__file__, OUT / "queue.py.snapshot")
    settings = {k: paired[k] for k in ("model", "seed", "budget", "gpu", "cases", "order", "efforts", "max_concurrent_total")}
    manifest = dict(settings, endpoint=endpoint, tool="Tool v2 via standalone Responses harness",
                    predecessor=str(CODEX), source_run=str(PAST), source_sha256=expected,
                    queue_sha256=digest(Path(__file__)), created=timestamp(),
                    git=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
    save(OUT / "manifest.json", manifest)
    save(HERE / "selection.json", manifest)
    with (OUT / "supervisor.log").open("xb") as log:
        p = subprocess.Popen([sys.executable, "-Bu", __file__, "supervise"], cwd=ROOT,
                             stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    print(f"Supervisor {p.pid}. Output {OUT}", flush=True)


def metrics(rows):
    rows = list(rows)
    n = len(rows)
    wins = sum(int(row["success"]) for row in rows)
    return dict(scored=n, successes=wins, sr=wins / n if n else None,
                mean_spl=mean(row["spl"] for row in rows) if n else None)


def terminate(sig, _frame):
    raise SystemExit(128 + sig)


def check_shared_gpu(gpu):
    check_gpu(gpu, 3000, allow_shared=True)
    table = subprocess.check_output(["nvidia-smi", "-i", str(gpu)], text=True, timeout=15)
    residents = re.findall(r"^\|\s*\d+\s+\S+\s+\S+\s+(\d+)\s+[CG+]+\s+", table, re.M)
    for pid in residents:
        try:
            args = Path(f"/proc/{pid}/cmdline").read_bytes().decode().split("\0")
        except FileNotFoundError as exc:
            raise RuntimeError(f"Cannot verify GPU {gpu} process PID {pid}.") from exc
        if args[2:4] != [str(CODEX / "source" / "run.py"), "worker"]:
            raise RuntimeError(f"GPU {gpu} has an unrelated process (PID {pid}).")


def start_now():
    state = read(OUT / "status.json")
    if state["active"] or state["phase"] != "waiting_for_codex":
        print(f"Current phase is {state['phase']}. Queue left in place.", flush=True)
        return
    manifest = read(OUT / "manifest.json")
    if state["queued"] != manifest["order"]:
        raise RuntimeError("The waiting queue has already dispatched work.")
    check_shared_gpu(manifest["gpu"])
    old_pid = state["supervisor"]
    fd = os.pidfd_open(old_pid)
    try:
        args = Path(f"/proc/{old_pid}/cmdline").read_bytes().decode().split("\0")
        if Path(args[-3]).resolve() != Path(__file__).resolve() or args[-2] != "supervise":
            raise RuntimeError("The recorded supervisor no longer belongs to this queue.")
        if read(OUT / "status.json")["phase"] != "waiting_for_codex":
            raise RuntimeError("The recorded supervisor has already started dispatch.")
        signal.pidfd_send_signal(fd, signal.SIGTERM)
        if not select.select([fd], [], [], 15)[0]:
            raise RuntimeError("The previous supervisor did not exit.")
    finally:
        os.close(fd)
    if any((OUT / arm).exists() for arm in manifest["efforts"]):
        raise RuntimeError("The previous supervisor created an attempt directory.")
    cpus = sorted(os.sched_getaffinity(0))
    spare = cpus[2:4] or cpus[:2]
    shutil.copyfile(__file__, OUT / "queue_start_now.py.snapshot")
    save(OUT / "schedule_update.json", dict(utc=timestamp(), start_after_codex=False,
         share_gpu_with=str(CODEX), previous_supervisor=old_pid, max_concurrent_total=1,
         worker_cpus=spare, queue_sha256=digest(Path(__file__))))
    with (OUT / "supervisor_start_now.log").open("xb") as log:
        p = subprocess.Popen([sys.executable, "-Bu", __file__, "supervise"], cwd=ROOT,
                             stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    print(f"Supervisor {p.pid}. Start now on GPU {manifest['gpu']}.", flush=True)


def supervise():
    m = read(OUT / "manifest.json")
    overlap = (OUT / "schedule_update.json").is_file()
    scores = {arm: {} for arm in m["efforts"]}
    skips = {arm: {} for arm in m["efforts"]}
    planned = m["order"].copy()
    p = active = None
    env = model_environment("streamvln")
    for name in ("CUDA_VISIBLE_DEVICES", "DEEPSEEK_API_KEY", "RECOVERY_API_KEY", "OPENAI_API_KEY"):
        env.pop(name, None)
    env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def write(phase, detail=None):
        arms = {}
        for arm, entries in scores.items():
            rows = entries.values()
            arms[arm] = dict(current=metrics(rows), original=metrics(r["original"] for r in rows),
                             mean_recovery_s=mean(r["timing"]["recovery_s"] for r in rows) if rows else None,
                             results=entries, technical_skips=skips[arm])
        status = dict(phase=phase, utc=timestamp(), supervisor=os.getpid(), gpu=m["gpu"], active=active,
                      queued=planned, arms=arms, predecessor=None if overlap else str(CODEX),
                      parallel_with_codex=overlap, detail=detail)
        save(OUT / "status.json", status)
        return status

    signal.signal(signal.SIGTERM, terminate)
    try:
        while not overlap and not (CODEX / "summary.json").is_file():
            state = read(CODEX / "status.json")
            if state["phase"] == "interrupted":
                write("waiting_for_codex", "The Codex run ended without a final summary.")
                return
            write("waiting_for_codex", state["phase"])
            time.sleep(8)
        if digest(model_root("streamvln") / "config" / CONFIG) != m["source_sha256"][CONFIG]:
            raise ValueError("The live Habitat config differs from the frozen scoring config.")
        while planned:
            arm, case = planned[0]
            for attempt in (1, 2):
                while True:
                    try:
                        if overlap:
                            check_shared_gpu(m["gpu"])
                        else:
                            check_gpu(m["gpu"], 3000)
                    except RuntimeError as err:
                        write("waiting_for_gpu", str(err))
                        time.sleep(15)
                    else:
                        break
                dest = OUT / arm / case / f"attempt_{attempt:02d}"
                dest.parent.mkdir(parents=True, exist_ok=True)
                cmd = [str(model_python("streamvln")), "-Bu", __file__, "worker", arm, case, str(dest)]
                started = time.monotonic()
                with (dest.parent / f"worker_{attempt:02d}.log").open("xb") as log:
                    p = subprocess.Popen(cmd, cwd=model_root("streamvln"), env=env,
                                         stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
                active = dict(arm=arm, case=case, attempt=attempt, pid=p.pid, started_utc=timestamp())
                write("running")
                rc = p.wait()
                wall = time.monotonic() - started
                active = None
                if rc == 0 and (dest / "result.json").is_file():
                    result = read(dest / "result.json")
                    row = m["cases"][case]
                    assert (result["episode_id"], result["seed"], result["original"]) == (
                        row["episode_id"], m["seed"], row["baseline"])
                    recovery = ((dest / "result.json").stat().st_mtime_ns -
                                (dest / "placement.json").stat().st_mtime_ns) / 1e9
                    timing = dict(recovery_s=recovery, worker_wall_s=wall)
                    save(dest / "timing.json", timing)
                    score = dict(result, attempt=attempt, timing=timing)
                    save(dest.parent / "score.json", score)
                    scores[arm][case] = score
                    break
                if attempt == 2:
                    skips[arm][case] = str(dest.relative_to(OUT))
            planned.pop(0)
        final = write("completed_with_skips" if any(skips.values()) else "completed")
        save(OUT / "summary.json", final)
        with (HERE / "README.md").open("a") as report:
            for arm, score in final["arms"].items():
                report.write(f"\n{arm} 技术跳过 {len(score['technical_skips'])} 条。")
                for key, label in (("current", "自建 harness"), ("original", "同批原版")):
                    stat = score[key]
                    if stat["scored"]:
                        report.write(f"{label} SR {stat['successes']}/{stat['scored']}（{stat['sr']:.2%}），"
                                     f"平均 SPL {stat['mean_spl']:.4f}。")
                    else:
                        report.write(f"{label} 暂无，已评分 0 条。")
                if score["mean_recovery_s"] is not None:
                    report.write(f"平均恢复耗时 {score['mean_recovery_s']:.1f} 秒。")
                report.write("\n")
    except BaseException:
        if p is not None and p.poll() is None:
            p.terminate()
            p.wait()
        active = None
        write("interrupted")
        raise


def worker():
    import core

    signal.signal(signal.SIGTERM, terminate)
    update = OUT / "schedule_update.json"
    cpus = read(update)["worker_cpus"] if update.exists() else sorted(os.sched_getaffinity(0))[:2]
    os.sched_setaffinity(0, cpus)
    if KEY_FILE.stat().st_mode & 0o077:
        raise PermissionError("The Astra key file must be private.")
    key = dict(line.split("=", 1) for line in KEY_FILE.read_text().splitlines() if line)["ASTRA_API_KEY"]
    os.environ["RECOVERY_API_KEY"] = key
    arm, case, dest = sys.argv[2:]
    m = read(OUT / "manifest.json")
    core.__path__.insert(0, str(RUNTIME))
    runner = RUNTIME / RUNNER
    sys.argv = [str(runner), "--worker", "--case", str(OUT / "inputs" / case), "--output", dest,
                "--gpu", str(m["gpu"]), "--model", m["model"], "--effort", arm,
                "--responses-endpoint", m["endpoint"]]
    runpy.run_path(str(runner), run_name="__main__")


if __name__ == "__main__":
    {"submit": submit, "start-now": start_now, "supervise": supervise, "worker": worker}[sys.argv[1]]()
