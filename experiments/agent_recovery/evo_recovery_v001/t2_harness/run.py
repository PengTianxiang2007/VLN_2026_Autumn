"""StreamVLN T2 with the original Codex runner or direct multimodal API tools."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
T2 = HERE.parent / "run_20261219_stream_three_full_01"
PROTO = HERE.parent / "run_20261219_stream_three_modes_01"
OUTPUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
sys.path[:0] = [str(PROTO), str(ROOT)]
import full
import modes
from core.evo_recovery.harness import responses_endpoint, select_runner
from core.evo_recovery.memory import save
from core.paths import model_environment, model_python, model_root

CODEX = modes.base.run_codex
CONTRACT = full.read(T2 / "policy.json")
BASE = full.read(T2 / "launch.json")


def configure(backend, model, effort, api_key=None):
    """Called once per worker. Alarm.run resolves globals in the original controller module."""
    base = modes.base
    if base.TOOLS != CONTRACT["tools"]:
        raise RuntimeError("The T2 tool contract has changed")
    base.run_codex = select_runner(backend, CODEX, api_key=api_key)
    base.PROMPT = CONTRACT["prompt"]
    modes.MODEL = base.MODEL = model
    modes.EFFORT = base.EFFORT = effort
    modes.SolEpisode.version = f"M192-T2-{backend}-{model}-{effort}"
    return modes


def connection(backend):
    if backend == "deepseek":
        return "https://api.deepseek.com/chat/completions"
    if backend == "responses":
        # Keep private endpoint paths and authorization outside of experiment files.
        return hashlib.sha256(responses_endpoint().encode()).hexdigest()
    return full.digest(modes.base.BINARY)


def prepare(args, api_key=None):
    cfg = dict(BASE)
    ids = args.ids if args.ids is not None else cfg["ids"]
    if not ids or len(set(ids)) != len(ids) or not set(ids) <= set(BASE["ids"]):
        raise ValueError("Choose unique OpenNav-100 episode IDs")
    cards = [*args.gpus, args.supervisor_gpu]
    if len(set(cards)) != len(cards) or min(cards) < 0:
        raise ValueError("Each worker and the supervisor need a distinct GPU")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run_id):
        raise ValueError("Invalid run ID")
    v = configure(args.backend, args.model, args.effort, api_key)
    dest = OUTPUT / args.run_id
    cfg.update(utc=full.now(), tag=args.run_id, ids=ids, workers=args.gpus, qwen_gpu=args.supervisor_gpu,
               variant="t2", policy=v.SolEpisode.version, model=v.MODEL, effort=v.EFFORT,
               backend=args.backend, provider="codex_peng" if args.backend == "codex" else args.backend,
               recovery_launcher=str(v.base.BINARY) if args.backend == "codex" else "core.rsi_harness",
               isolation={args.backend: connection(args.backend)}, service_dir=str(dest.relative_to(ROOT/'outputs')/'service'),
               reserve_percent=0, pause_at_remaining=None,
               commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
    sources = cfg["source"].copy()
    for name, sha in sources.items():
        if full.digest(ROOT / name) != sha:
            raise RuntimeError(f"Frozen T2 source differs: {name}")
    for path in [Path(__file__).resolve(), T2/"policy.json", T2/"launch.json", full.RPC/"prepare.py",
                 ROOT/"core/evo_recovery/harness.py", ROOT/"core/evo_recovery/service.py",
                 ROOT/"core/rsi_harness.py", ROOT/"core/recovery_harness.py", ROOT/"core/recovery_responses.py"]:
        sources[str(path.relative_to(ROOT))] = full.digest(path)
    cfg["source"] = sources
    evaluator = model_root("streamvln") / "streamvln/streamvln_eval_rxr.py"
    if full.digest(evaluator) != cfg["evaluator_sha256"]:
        raise RuntimeError("StreamVLN evaluator changed")
    dest.mkdir(parents=True, exist_ok=False)
    for sub in ("service", "locks", "episodes"):
        (dest/sub).mkdir()
    for name in sources:
        target = dest / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    shutil.copyfile(evaluator, dest/"source/streamvln_eval_rxr.py")
    (dest/"episodes.txt").write_text("\n".join(ids)+"\n")
    shutil.copyfile(T2/"policy.json", dest/"policy.json")
    save(dest/"launch.json", cfg)
    return dest, cfg


def worker(run_id, gpu):
    full.OUT = OUTPUT / run_id
    full.SERVICE = full.OUT / "service"
    cfg = full.read(full.OUT / "launch.json")
    backend = cfg["backend"]
    if cfg["isolation"] != {backend: connection(backend)}:
        raise RuntimeError("Recovery backend changed after launch")
    api_key = sys.stdin.readline().strip() if backend == "deepseek" else None
    full.policy = lambda: configure(backend, cfg["model"], cfg["effort"], api_key)
    # The original quota callback talks to the CLI. Neither backend needs a quota query.
    full.read_counter = lambda: None
    full.navigate(gpu)


def launch(args):
    from core.evo_recovery.service import local_server
    from scripts.evaluate import check_gpu
    for gpu in args.gpus:
        check_gpu(gpu, 30000)
    check_gpu(args.supervisor_gpu, 35000)
    api_key = None
    if args.backend == "deepseek":
        api_key = (sys.stdin.readline() if args.key_stdin else os.environ.pop("RECOVERY_API_KEY", "")).strip()
        if not args.model.startswith("deepseek-"):
            raise ValueError("Specify --model deepseek-flash or another DeepSeek model")
    dest, cfg = prepare(args, api_key)
    print("Run directory", dest, flush=True)
    service = dest/"service"
    jobs = []
    try:
        with local_server(cfg["qwen_gpu"], "route53-qwen27b", service, max_seqs=14,
                          kv_bytes=10*1024**3, eager_read=True) as url:
            (service/"port").write_text(str(urlsplit(url).port))
            for gpu in cfg["workers"]:
                env = model_environment("streamvln", gpu)
                if args.backend != "responses":
                    env.pop("RECOVERY_API_KEY", None)
                env["CUDA_VISIBLE_DEVICES"] = subprocess.check_output(
                    ["nvidia-smi", "-i", str(gpu), "--query-gpu=uuid", "--format=csv,noheader"], text=True).strip()
                cmd = [str(model_python("streamvln")), "-Bu", str(HERE/"run.py"), "_worker", args.run_id, str(gpu)]
                with (dest/f"gpu{gpu}.log").open("xb") as log:
                    jobs.append(subprocess.Popen(cmd, cwd=model_root("streamvln"), env=env,
                                                 stdin=subprocess.PIPE if api_key else subprocess.DEVNULL,
                                                 stdout=log, stderr=subprocess.STDOUT))
                    if api_key:
                        with jobs[-1].stdin as stream:
                            stream.write((api_key + "\n").encode())
            codes = [p.wait() for p in jobs]
            count = len(list(dest.glob("episodes/*/scored.json")))
            save(dest/"exit.json", dict(utc=full.now(), codes=codes, scored=count))
            if any(codes) or count != len(cfg["ids"]):
                raise RuntimeError(f"Incomplete run ({count} scored). See {dest}")
    finally:
        for p in jobs:
            if p.poll() is None:
                p.terminate()
                p.wait()


def main():
    os.umask(0o077)
    if sys.argv[1:2] == ["_worker"]:
        worker(sys.argv[2], int(sys.argv[3]))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["codex", "responses", "deepseek"], required=True)
    parser.add_argument("--key-stdin", action="store_true", help="Read the DeepSeek API key privately from stdin")
    parser.add_argument("--model", default=BASE["model"])
    parser.add_argument("--effort", default=BASE["effort"])
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--ids", nargs="+", help="Default: all 100 frozen T2 tasks")
    parser.add_argument("--gpus", nargs="+", type=int, default=BASE["workers"])
    parser.add_argument("--supervisor-gpu", type=int, default=BASE["qwen_gpu"])
    launch(parser.parse_args())


if __name__ == "__main__":
    main()
