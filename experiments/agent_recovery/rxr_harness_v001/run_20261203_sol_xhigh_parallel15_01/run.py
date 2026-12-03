"""Run the same 15 frozen recovery inputs simultaneously with Sol xhigh."""
import os
from pathlib import Path
import runpy
import shutil
import signal
from statistics import mean
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from experiments.agent_recovery.rxr_harness_v001.run_20261203_astra_paired_serial15_01 import run as paired
from core.paths import model_environment, model_python, model_root

OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
PREVIOUS = paired.OUT
MODEL, EFFORT, LIMIT = "gpt-6.2-sol", "xhigh", 15
read, save = paired.read, paired.save


def submit():
    prev = read(PREVIOUS / "manifest.json")
    cases = prev["cases"]
    assert len(cases) == len({v["episode_id"] for v in cases.values()}) == LIMIT
    own = set()
    for a in read(PREVIOUS / "status.json")["active"].values():
        args = Path(f"/proc/{a['pid']}/cmdline")
        if args.exists() and str(PREVIOUS).encode() in args.read_bytes():
            own.add(a["pid"])
    paired.admit(own)
    paired.check_gpu(paired.GPU, LIMIT * 1400 + 1536, allow_shared=True)
    cpus = sorted(os.sched_getaffinity(0))[4:]
    assert len(cpus) >= 2 * LIMIT
    if paired.KEY_FILE.stat().st_mode & 0o077:
        raise PermissionError("Need a private endpoint key file.")
    OUT.mkdir(parents=True, exist_ok=False)
    runtime = OUT / "source" / "harness"
    shutil.copytree(PREVIOUS / "source" / "harness", runtime, ignore=shutil.ignore_patterns("__pycache__"))
    hashes = prev["source_sha256"]["harness"]
    for name, sha in hashes.items():
        assert paired.digest(runtime / name) == sha
    assert hashes["vln_rxr.yaml"] == paired.digest(model_root("streamvln") / "config/vln_rxr.yaml")
    shutil.copytree(PREVIOUS / "inputs", OUT / "inputs")
    for case, row in cases.items():
        for name, sha in row["sha256"].items():
            assert paired.digest(OUT / "inputs" / case / name) == sha
    shutil.copyfile(__file__, OUT / "queue.py.snapshot")
    manifest = dict(model=MODEL, effort=EFFORT, max_concurrent=LIMIT, cases=cases, gpu=paired.GPU,
                    seed=prev["seed"], budget=prev["budget"], harness_endpoint=prev["harness_endpoint"],
                    source_manifest=str(PREVIOUS / "manifest.json"), source_sha256=hashes,
                    cpu_pairs={case: cpus[2*i:2*i+2] for i, case in enumerate(cases)},
                    launcher_sha256=paired.digest(HERE / "run.py"), shared_launcher_sha256=paired.digest(Path(paired.__file__)),
                    git=subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True).strip(), utc=paired.utc())
    save(OUT / "manifest.json", manifest)
    save(HERE / "selection.json", manifest)
    with (OUT / "supervisor.log").open("xb") as stream:
        proc = subprocess.Popen([sys.executable, "-Bu", __file__, "supervise"], cwd=ROOT, stdin=subprocess.DEVNULL,
                                stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
    print(f"Supervisor {proc.pid}. {OUT}", flush=True)


def worker():
    import core

    signal.signal(signal.SIGTERM, paired.terminate)
    case, folder = sys.argv[2:]
    d = Path(folder)
    m = read(OUT / "manifest.json")
    os.sched_setaffinity(0, m["cpu_pairs"][case])
    if paired.KEY_FILE.stat().st_mode & 0o077:
        raise PermissionError("Need a private endpoint key file.")
    os.environ["RECOVERY_API_KEY"] = dict(line.split("=", 1) for line in paired.KEY_FILE.read_text().splitlines() if line)["ASTRA_API_KEY"]
    runtime = OUT / "source" / "harness"
    core.__path__.insert(0, str(runtime))
    runner = runtime / paired.RUNNER
    sys.argv = [str(runner), "--worker", "--case", str(OUT / "inputs" / case), "--output", folder,
                "--model", m["model"], "--effort", m["effort"], "--gpu", str(m["gpu"]),
                "--responses-endpoint", m["harness_endpoint"]]
    start, started = time.monotonic(), paired.utc()
    try:
        runpy.run_path(str(runner), run_name="__main__")
    finally:
        if d.is_dir():
            timing = dict(started_utc=started, ended_utc=paired.utc(), worker_wall_s=time.monotonic()-start)
            if (d / "result.json").exists():
                timing["recovery_s"] = ((d / "result.json").stat().st_mtime_ns - (d / "placement.json").stat().st_mtime_ns) / 1e9
            save(d / "timing.json", timing)


def supervise():
    signal.signal(signal.SIGTERM, paired.terminate)
    m = read(OUT / "manifest.json")
    pending = [(case, 1) for case in m["cases"]]
    active, scores, skips = {}, {}, {}
    env = model_environment("streamvln")
    for key in ("CUDA_VISIBLE_DEVICES", "RECOVERY_API_KEY", "OPENAI_API_KEY", "DEEPSEEK_API_KEY"):
        env.pop(key, None)
    env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def status(phase):
        rows = scores.values()
        state = dict(utc=paired.utc(), phase=phase, supervisor=os.getpid(), queued=len(pending),
                     active={c:dict(pid=p.pid, attempt=n, path=str(d.relative_to(OUT))) for c,(p,n,d) in active.items()},
                     current=paired.metrics(rows), original=paired.metrics(r["original"] for r in rows),
                     mean_moves=mean(r["moves"] for r in rows) if rows else None,
                     mean_recovery_s=mean(r["timing"]["recovery_s"] for r in rows) if rows else None,
                     mean_worker_s=mean(r["timing"]["worker_wall_s"] for r in rows) if rows else None,
                     results=scores, technical_skips=skips)
        save(OUT / "status.json", state)
        return state

    try:
        while pending or active:
            for case,(proc,attempt,d) in list(active.items()):
                rc = proc.poll()
                if rc is None:
                    continue
                del active[case]
                if rc == 0 and (d / "result.json").is_file():
                    r = read(d / "result.json")
                    expected = m["cases"][case]
                    assert (r["episode_id"], r["seed"], r["original"]) == (expected["episode_id"], m["seed"], expected["baseline"])
                    scores[case] = dict(r, timing=read(d / "timing.json"), attempt=attempt)
                    save(d.parent / "score.json", scores[case])
                elif attempt == 1:
                    pending.append((case, 2))
                else:
                    skips[case] = str(d.relative_to(OUT))
            while pending and len(active) < LIMIT:
                case, attempt = pending.pop(0)
                d = OUT / "xhigh" / case / f"attempt_{attempt:02d}"
                d.parent.mkdir(parents=True, exist_ok=True)
                cmd = [str(model_python("streamvln")), "-Bu", __file__, "worker", case, str(d)]
                with (d.parent / f"worker_{attempt:02d}.log").open("xb") as stream:
                    proc = subprocess.Popen(cmd, cwd=model_root("streamvln"), env=env, stdin=subprocess.DEVNULL,
                                            stdout=stream, stderr=subprocess.STDOUT)
                active[case] = proc, attempt, d
            if active:
                status("running")
                time.sleep(4)
        final = status("completed_with_skips" if skips else "completed")
        save(OUT / "summary.json", final)
        with (HERE / "README.md").open("a") as report:
            report.write(f"\n最终已评分 {len(scores)}/15，技术跳过 {len(skips)} 条。")
            for key,label in (("current", "Sol"), ("original", "同批原版")):
                stat = final[key]
                if stat["scored"]:
                    report.write(f"{label} SR {stat['successes']}/{stat['scored']}（{stat['sr']:.2%}），平均 SPL {stat['mean_spl']:.4f}。")
                else:
                    report.write(f"{label}暂无，已评分 0 条。")
            if scores:
                report.write(f"平均恢复时间 {final['mean_recovery_s']:.1f} 秒，平均步数 {final['mean_moves']:.1f}。")
            report.write("\n")
    finally:
        for proc,_,_ in active.values():
            if proc.poll() is None:
                proc.terminate()
        for proc,_,_ in active.values():
            proc.wait()
        if not (OUT / "summary.json").is_file():
            active.clear()
            status("interrupted")


if __name__ == "__main__":
    {"submit": submit, "supervise": supervise, "worker": worker}[sys.argv[1]]()
