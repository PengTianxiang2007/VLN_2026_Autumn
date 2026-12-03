"""Run a paired Astra timing experiment with one serial worker per implementation."""
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import re
import runpy
import shutil
import signal
import socket
from statistics import mean
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
SAMPLE = HERE.with_name("run_20261203_direct_astra_xhigh20_01") / "selection.json"
INPUTS = OUT.with_name("run_20261203_codex_astra_tool_v2_xhigh_low126_02")
VERIFIED = {
    "codex": OUT.with_name("run_20261203_codex_astra_xhigh_low_serial2_01"),
    "harness": OUT.with_name("run_20261203_direct_astra_xhigh_low_serial2_01"),
}
EFFORTS = ("xhigh", "low")
SIZE, SAMPLE_SEED, GPU = 15, 20261203, 1
KEY_FILE = ROOT / ".env.astra-cf-recovery"
RUNNER = "run_rxr_recovery_harness.py"
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
from core.paths import model_environment, model_python, model_root
from evaluate import check_gpu


def read(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
    temp.replace(path)


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def admit(owned_pids):
    check_gpu(GPU, 3000, allow_shared=True)
    table = subprocess.check_output(["nvidia-smi", "-i", str(GPU)], text=True, timeout=15)
    rows = re.findall(r"^\|\s*\d+\s+\S+\s+\S+\s+(\d+)\s+[CG+]+\s+", table, re.M)
    other = set(map(int, rows)) - owned_pids
    if other:
        raise RuntimeError(f"GPU {GPU} busy with other processes: {sorted(other)}")


def submit():
    admit(set())
    with socket.create_connection(("127.0.0.1", 7892), timeout=5):
        pass
    if KEY_FILE.stat().st_mode & 0o077:
        raise PermissionError("The Astra key file must be private.")
    cpu_ids = sorted(os.sched_getaffinity(0))
    if len(cpu_ids) < 4:
        raise RuntimeError("The two established worker configurations require four available CPUs.")

    pool = sorted(read(SAMPLE)["cases"], key=lambda row: row["case"])
    assert len({row["episode_id"] for row in pool}) == len(pool) == 20
    selected = random.Random(SAMPLE_SEED).sample(pool, SIZE)
    ref = read(INPUTS / "manifest.json")
    workers = {name: read(path / "manifest.json") for name, path in VERIFIED.items()}
    for spec in workers.values():
        assert (spec["model"], spec["seed"], spec["budget"], spec["gpu"]) == (
            ref["model"], ref["seed"], ref["budget"], GPU)
    config = model_root("streamvln") / "config" / "vln_rxr.yaml"
    assert digest(config) == workers["harness"]["source_sha256"][config.name]
    OUT.mkdir(parents=True, exist_ok=False)
    for name, p in VERIFIED.items():
        dest = OUT / "source" / name
        shutil.copytree(p / "source", dest, ignore=shutil.ignore_patterns("__pycache__"))
        for relative, expected in workers[name]["source_sha256"].items():
            assert digest(dest / relative) == expected, f"Frozen worker differs: {name}/{relative}"
    cases = {}
    order = []
    for index, row in enumerate(selected):
        case = row["case"]
        dest = OUT / "inputs" / case
        shutil.copytree(INPUTS / "inputs" / case, dest)
        task = ref["cases"][case]
        plan = read(dest / "plan.json")
        assert (plan["task"]["episode_id"], plan["handoff_frame"], plan["seed"], plan["movement_budget"]) == (
            row["episode_id"], row["handoff"], ref["seed"], ref["budget"])
        assert task["baseline"] == row["original"]
        for name, expected in task["sha256"].items():
            assert digest(dest / name) == expected, f"Frozen input differs: {case}/{name}"
        cases[case] = task
        efforts = EFFORTS if index % 2 == 0 else EFFORTS[::-1]
        order.extend((effort, case) for effort in efforts)
    shutil.copyfile(__file__, OUT / "queue.py.snapshot")
    plan = dict(model=ref["model"], seed=ref["seed"], budget=ref["budget"], gpu=GPU, efforts=EFFORTS,
                cases=cases, order=order, sample_source=str(SAMPLE), sampling_seed=SAMPLE_SEED,
                max_concurrent_per_implementation=1, cpu_affinity={"codex": cpu_ids[:2], "harness": cpu_ids[2:4]},
                codex_proxy=workers["codex"]["proxy"], harness_endpoint=workers["harness"]["endpoint"],
                source_run={k: str(p) for k, p in VERIFIED.items()},
                source_sha256={k: m["source_sha256"] for k, m in workers.items()},
                launcher_sha256=digest(Path(__file__)), created=utc(),
                git=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
    save(HERE / "selection.json", plan)
    save(OUT / "manifest.json", plan)
    with (OUT / "supervisor.log").open("xb") as log:
        p = subprocess.Popen([sys.executable, "-Bu", __file__, "supervise"], cwd=ROOT,
                             stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    print(f"Supervisor {p.pid}. Queued {len(order)} Codex and {len(order)} harness runs. {OUT}", flush=True)


def terminate(sig, _frame):
    raise SystemExit(128 + sig)


def harness_worker():
    import core

    signal.signal(signal.SIGTERM, terminate)
    effort, case, path = sys.argv[2:]
    dest = Path(path)
    m = read(OUT / "manifest.json")
    os.sched_setaffinity(0, m["cpu_affinity"]["harness"])
    if KEY_FILE.stat().st_mode & 0o077:
        raise PermissionError("The Astra key file must be private.")
    os.environ["RECOVERY_API_KEY"] = dict(
        line.split("=", 1) for line in KEY_FILE.read_text().splitlines() if line)["ASTRA_API_KEY"]
    runtime = OUT / "source" / "harness"
    core.__path__.insert(0, str(runtime))
    runner = runtime / RUNNER
    sys.argv = [str(runner), "--worker", "--case", str(OUT / "inputs" / case), "--output", path,
                "--gpu", str(GPU), "--model", m["model"], "--effort", effort,
                "--responses-endpoint", m["harness_endpoint"]]
    start, started = time.monotonic(), utc()
    try:
        runpy.run_path(str(runner), run_name="__main__")
    finally:
        if dest.is_dir():
            timing = dict(started_utc=started, ended_utc=utc(), worker_wall_s=time.monotonic() - start)
            if (dest / "result.json").is_file():
                timing["recovery_s"] = ((dest / "result.json").stat().st_mtime_ns -
                                        (dest / "placement.json").stat().st_mtime_ns) / 1e9
            save(dest / "timing.json", timing)


def start_worker(name, effort, case, attempt, manifest, env):
    dest = OUT / name / effort / case / f"attempt_{attempt:02d}"
    command = [str(model_python("streamvln")), "-Bu"]
    if name == "codex":
        shutil.copytree(OUT / "inputs" / case, dest)
        plan = read(dest / "plan.json")
        save(dest / "plan.json", dict(plan, model=manifest["model"], effort=effort, gpu=GPU, cpu_pair=0))
        command += [str(OUT / "source" / "codex" / "run.py"), "worker", str(dest)]
        log = dest / "worker.log"
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        command += [__file__, "harness-worker", effort, case, str(dest)]
        log = dest.parent / f"worker_{attempt:02d}.log"
    with log.open("xb") as stream:
        proc = subprocess.Popen(command, cwd=model_root("streamvln"), env=env,
                                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
    active = dict(case=case, effort=effort, attempt=attempt, pid=proc.pid, started_utc=utc(),
                  path=str(dest.relative_to(OUT)))
    return proc, dest, active


def metrics(rows):
    rows = list(rows)
    n = len(rows)
    wins = sum(int(row["success"]) for row in rows)
    return dict(scored=n, successes=wins, sr=wins / n if n else None,
                mean_spl=mean(row["spl"] for row in rows) if n else None)


def paired_timing(reference, candidate):
    cases = {}
    for case in reference.keys() & candidate.keys():
        r, c = reference[case], candidate[case]
        r_time, c_time = (entry["timing"]["recovery_s"] for entry in (r, c))
        cases[case] = dict(reference_s=r_time, candidate_s=c_time, saved_s=r_time-c_time,
                           reference_moves=r["moves"], candidate_moves=c["moves"])
    if not cases:
        return dict(pairs=0, cases={})
    reference_s = mean(row["reference_s"] for row in cases.values())
    candidate_s = mean(row["candidate_s"] for row in cases.values())
    saved = reference_s - candidate_s
    return dict(pairs=len(cases), reference_mean_s=reference_s, candidate_mean_s=candidate_s,
                mean_saved_s=saved, saved_fraction=saved / reference_s if reference_s else None, cases=cases)


def supervise():
    m = read(OUT / "manifest.json")
    pending = {k: deque((effort, case, 1) for effort, case in m["order"]) for k in VERIFIED}
    running = {}
    scores = {k: {effort: {} for effort in EFFORTS} for k in VERIFIED}
    skips = {k: {effort: {} for effort in EFFORTS} for k in VERIFIED}
    env = model_environment("streamvln")
    for key in ("CUDA_VISIBLE_DEVICES", "DEEPSEEK_API_KEY", "RECOVERY_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "CODEX_API_KEY"):
        env.pop(key, None)
    env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    batch_start = time.monotonic()

    def status(phase, detail=None):
        groups = {}
        for name, efforts in scores.items():
            groups[name] = {}
            for effort, entries in efforts.items():
                rows = entries.values()
                groups[name][effort] = dict(current=metrics(rows), original=metrics(r["original"] for r in rows),
                    mean_moves=mean(r["moves"] for r in rows) if rows else None,
                    mean_recovery_s=mean(r["timing"]["recovery_s"] for r in rows) if rows else None,
                    mean_worker_s=mean(r["timing"]["worker_wall_s"] for r in rows) if rows else None,
                    results=entries, technical_skips=skips[name][effort])
        result = dict(utc=utc(), supervisor=os.getpid(), phase=phase, gpu=GPU, expected=4*SIZE, groups=groups,
                      active={k: r[2] for k, r in running.items()}, queued={k: len(q) for k, q in pending.items()},
                      detail=detail, elapsed_s=time.monotonic()-batch_start)
        save(OUT / "status.json", result)
        return result

    signal.signal(signal.SIGTERM, terminate)
    try:
        while any(pending.values()) or running:
            for name, (proc, dest, job) in list(running.items()):
                rc = proc.poll()
                if rc is None:
                    continue
                del running[name]
                effort, case, attempt = job["effort"], job["case"], job["attempt"]
                if rc == 0 and (dest / "result.json").is_file():
                    row = read(dest / "result.json")
                    expected = m["cases"][case]
                    assert (row["episode_id"], row["original"], row.get("seed", m["seed"])) == (
                        expected["episode_id"], expected["baseline"], m["seed"])
                    score = dict(row, attempt=attempt, timing=read(dest / "timing.json"))
                    save(dest.parent / "score.json", score)
                    scores[name][effort][case] = score
                elif attempt == 1:
                    pending[name].appendleft((effort, case, 2))
                else:
                    skips[name][effort][case] = str(dest.relative_to(OUT))
            detail = None
            for name, jobs in pending.items():
                if name in running or not jobs:
                    continue
                try:
                    admit({p.pid for p, _, _ in running.values()})
                except RuntimeError as err:
                    detail = str(err)
                    break
                effort, case, attempt = jobs.popleft()
                running[name] = start_worker(name, effort, case, attempt, m, env)
            if any(pending.values()) or running:
                status("running" if running else "waiting_for_gpu", detail)
                time.sleep(5)
        phase = "completed_with_skips" if any(d for arms in skips.values() for d in arms.values()) else "completed"
        final = status(phase)
        comparisons = {f"{k}_low_vs_xhigh": paired_timing(v["xhigh"], v["low"]) for k, v in scores.items()}
        comparisons.update({f"{effort}_harness_vs_codex": paired_timing(scores["codex"][effort], scores["harness"][effort])
                            for effort in EFFORTS})
        save(OUT / "summary.json", dict(final, comparisons=comparisons))
        with (HERE / "README.md").open("a") as report:
            report.write(f"\n状态为 {phase}。\n")
            for name, by_effort in final["groups"].items():
                for effort, group in by_effort.items():
                    report.write(f"\n{name} {effort} 技术跳过 {len(group['technical_skips'])} 条。")
                    for key, label in (("current", "当前"), ("original", "同批原版")):
                        v = group[key]
                        if v["scored"]:
                            report.write(f"{label} SR {v['successes']}/{v['scored']}（{v['sr']:.2%}），"
                                         f"平均 SPL {v['mean_spl']:.4f}。")
                        else:
                            report.write(f"{label}暂无，已评分 0 条。")
                    if group["mean_recovery_s"] is not None:
                        report.write(f"平均恢复耗时 {group['mean_recovery_s']:.1f} 秒，平均步数 {group['mean_moves']:.1f}。")
                    report.write("\n")
            for name, comparison in comparisons.items():
                if comparison["pairs"]:
                    report.write(f"\n{name} 配对 {comparison['pairs']} 条，平均省时 {comparison['mean_saved_s']:.1f} 秒，"
                                 f"省时比例 {comparison['saved_fraction']:.2%}。\n")
    finally:
        for proc, _, _ in running.values():
            if proc.poll() is None:
                proc.terminate()
        for proc, _, _ in running.values():
            proc.wait()
        if not (OUT / "summary.json").exists():
            running.clear()
            status("interrupted")


if __name__ == "__main__":
    {"submit": submit, "supervise": supervise, "harness-worker": harness_worker}[sys.argv[1]]()
