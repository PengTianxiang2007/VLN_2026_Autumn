"""Run the frozen Codex Astra worker on two matched episodes, one worker at a time."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
from statistics import mean
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
PREVIOUS = OUT.with_name("run_20261203_codex_astra_tool_v2_xhigh_low126_02")
SAMPLE = HERE.with_name("run_20261203_direct_astra_xhigh20_01") / "selection.json"
ARMS = ("xhigh", "low")
GPU = 1
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
from core.paths import model_environment, model_python, model_root
from evaluate import check_gpu


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def submit():
    check_gpu(GPU, 3000)
    ref = read(PREVIOUS / "manifest.json")
    chosen = read(SAMPLE)["cases"][:2]
    assert len({row["episode_id"] for row in chosen}) == 2
    cases = {}
    OUT.mkdir(parents=True)
    shutil.copytree(PREVIOUS / "source", OUT / "source", ignore=shutil.ignore_patterns("__pycache__"))
    for name, expected in ref["source_sha256"].items():
        if digest(OUT / "source" / name) != expected:
            raise ValueError(f"Frozen worker source differs: {name}")
    for row in chosen:
        case = row["case"]
        src = PREVIOUS / "inputs" / case
        dest = OUT / "inputs" / case
        shutil.copytree(src, dest)
        cases[case] = ref["cases"][case]
        plan = read(dest / "plan.json")
        assert (plan["task"]["episode_id"], plan["handoff_frame"], plan["seed"], plan["movement_budget"]) == (
            row["episode_id"], row["handoff"], ref["seed"], ref["budget"])
        assert row["original"] == cases[case]["baseline"]
        for name, expected in cases[case]["sha256"].items():
            assert digest(dest / name) == expected, f"Frozen input differs: {case}/{name}"
    settings = {k: ref[k] for k in ("model", "seed", "budget", "role", "tool", "cli", "codex_home", "proxy", "source_sha256")}
    shutil.copyfile(__file__, OUT / "queue.py.snapshot")
    manifest = dict(settings, efforts=ARMS, max_concurrent_total=1, gpu=GPU, cases=cases,
                    order=[[arm, case] for arm in ARMS for case in cases],
                    sample=str(SAMPLE), reference_run=str(PREVIOUS), queue_sha256=digest(Path(__file__)),
                    git=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                    created=timestamp())
    save(HERE / "selection.json", dict(source=str(SAMPLE), cases=chosen))
    save(OUT / "manifest.json", manifest)
    with (OUT / "supervisor.log").open("xb") as log:
        proc = subprocess.Popen([sys.executable, "-Bu", __file__, "supervise"], cwd=ROOT,
                                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True)
    print(f"Supervisor {proc.pid}. Output {OUT}", flush=True)


def metrics(rows):
    rows = list(rows)
    n = len(rows)
    wins = sum(int(row["success"]) for row in rows)
    return dict(scored=n, successes=wins, sr=wins / n if n else None,
                mean_spl=mean(row["spl"] for row in rows) if n else None)


def supervise():
    manifest = read(OUT / "manifest.json")
    order = manifest["order"]
    results = {arm: {} for arm in ARMS}
    skips = {arm: {} for arm in ARMS}
    active = None
    worker = None
    started = time.monotonic()
    env = model_environment("streamvln")
    for name in ("CUDA_VISIBLE_DEVICES", "OPENAI_API_KEY", "OPENAI_BASE_URL", "CODEX_API_KEY"):
        env.pop(name, None)
    env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"

    def write_status(phase, detail=None):
        arms = {}
        for arm in ARMS:
            scores = results[arm].values()
            times = [row["timing"]["recovery_s"] for row in scores]
            arms[arm] = dict(current=metrics(scores), original=metrics(row["original"] for row in scores),
                             mean_recovery_s=mean(times) if times else None, results=results[arm],
                             technical_skips=skips[arm])
        status = dict(phase=phase, utc=timestamp(), supervisor=os.getpid(), gpu=GPU,
                      active=active, arms=arms, detail=detail, elapsed_s=time.monotonic() - started)
        save(OUT / "status.json", status)
        return status

    def terminate(sig, _frame):
        raise SystemExit(128 + sig)

    signal.signal(signal.SIGTERM, terminate)
    try:
        for arm, case in order:
            for attempt in (1, 2):
                while True:
                    try:
                        check_gpu(GPU, 3000)
                    except RuntimeError as err:
                        write_status("waiting_for_gpu", str(err))
                        time.sleep(15)
                    else:
                        break
                folder = OUT / arm / case / f"attempt_{attempt:02d}"
                shutil.copytree(OUT / "inputs" / case, folder)
                plan = read(folder / "plan.json")
                save(folder / "plan.json", dict(plan, model=manifest["model"], effort=arm, gpu=GPU, cpu_pair=0))
                cmd = [str(model_python("streamvln")), "-Bu", str(OUT / "source" / "run.py"), "worker", str(folder)]
                with (folder / "worker.log").open("xb") as log:
                    worker = subprocess.Popen(cmd, cwd=model_root("streamvln"), env=env,
                                              stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
                active = dict(arm=arm, case=case, attempt=attempt, pid=worker.pid, started_utc=timestamp())
                write_status("running")
                code = worker.wait()
                active = None
                if code == 0 and (folder / "result.json").is_file():
                    row = read(folder / "result.json")
                    expected = manifest["cases"][case]
                    assert (row["episode_id"], row["original"]) == (expected["episode_id"], expected["baseline"])
                    score = dict(row, attempt=attempt, timing=read(folder / "timing.json"))
                    save(folder.parent / "score.json", score)
                    results[arm][case] = score
                    break
                if attempt == 2:
                    skips[arm][case] = str(folder.relative_to(OUT))
        final = write_status("completed_with_skips" if any(skips.values()) else "completed")
        save(OUT / "summary.json", final)
        with (HERE / "README.md").open("a") as report:
            for arm, score in final["arms"].items():
                report.write(f"\n{arm} 技术跳过 {len(score['technical_skips'])} 条。")
                for key, label in (("current", "Codex"), ("original", "同批原版")):
                    stat = score[key]
                    if stat["scored"]:
                        report.write(f"{label} SR {stat['successes']}/{stat['scored']}（{stat['sr']:.2%}），"
                                     f"平均 SPL {stat['mean_spl']:.4f}。")
                    else:
                        report.write(f"{label} 暂无，已评分 0 条。")
                if score["mean_recovery_s"] is not None:
                    report.write(f"平均恢复耗时 {score['mean_recovery_s']:.1f} 秒。")
                report.write("\n")
    finally:
        if worker is not None and worker.poll() is None:
            worker.terminate()
            worker.wait()
        if not (OUT / "summary.json").exists():
            active = None
            write_status("interrupted")


if __name__ == "__main__":
    {"submit": submit, "supervise": supervise}[sys.argv[1]]()
