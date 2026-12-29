"""EvoRecoveryNav v001. Select explicit episode IDs. No training or shared memory."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.paths import model_environment, model_python, model_root, resource_root
from core.evo_recovery import VERSION
from core.evo_recovery.experts import Experts
from core.evo_recovery.habitat import World, cohort
from core.evo_recovery.memory import save
from core.evo_recovery.models import Client
from core.evo_recovery.runtime import Episode


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expert", choices=["asenavln", "streamvln"], required=True)
    p.add_argument("--benchmark", choices=["opennav100", "r2r", "rxr"], default="opennav100")
    p.add_argument("--ids", nargs="+", required=True)
    p.add_argument("--seed", type=int, default=100)
    p.add_argument("--mode", choices=["native", "online", "pairs"], default="online")
    p.add_argument("--sampling", choices=["evidence", "uniform"], default="evidence")
    p.add_argument("--at", type=int, help="Development decision frame, initial observation is 0")
    p.add_argument("--branches", default="BCDE", help="Paired controls after A. U uniform, F full history")
    p.add_argument("--budget", type=int, default=500, help="Single shared Habitat action budget including STOP")
    p.add_argument("--max-moves", type=int, default=24, help="Maximum physical steps per recovery")
    p.add_argument("--max-interventions", type=int, default=3)
    p.add_argument("--qwen-model", default="route53-qwen27b")
    p.add_argument("--qwen-gpu", type=int, help="Start a temporary local supervisor on a separate GPU")
    p.add_argument("--strong-model", default="gpt-6.1-terra")
    p.add_argument("--local-only", action="store_true", help="Use Qwen for all calls, no Responses endpoint")
    p.add_argument("--gpu", type=int, help="Idle physical GPU for resident expert")
    p.add_argument("--output", type=Path)
    p.add_argument("--check", action="store_true", help="CPU dataset and adapter check only")
    p.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args()
    if len(set(args.ids)) != len(args.ids) or not all(i.isdecimal() for i in args.ids):
        p.error("Provide unique decimal episode IDs")
    if args.budget < 1 or min(args.max_interventions, args.max_moves) < 0:
        p.error("Invalid budget")
    if args.mode == "pairs":
        if (args.at is None or not 0 <= args.at < args.budget or not args.branches
                or set(args.branches)-set("BCDEFU") or len(set(args.branches)) != len(args.branches)):
            p.error("Pairs requires --at within the budget and unique branches from BCDEFU")
    elif args.at is not None:
        p.error("--at is only valid in pairs mode")
    if not args.check and (args.gpu is None or args.output is None):
        p.error("Set --gpu and a fresh --output directory for navigation")
    if args.qwen_gpu is not None and (args.qwen_gpu == args.gpu or args.mode == "native"):
        p.error("The supervisor requires its own GPU and online or pairs mode")
    if args.output:
        args.output = args.output.resolve()
    return args


def enter_environment(args):
    env = model_environment(args.expert, args.gpu)
    if args.check:
        env["CUDA_VISIBLE_DEVICES"] = ""
    elif args.gpu is not None:
        env["CUDA_VISIBLE_DEVICES"] = subprocess.check_output(
            ["nvidia-smi", "-i", str(args.gpu), "--query-gpu=uuid", "--format=csv,noheader"],
            text=True).strip()
    python = str(model_python(args.expert))
    argv = sys.argv[1:]
    if args.output:
        argv = argv + ["--output", str(args.output)]
    os.chdir(model_root(args.expert))
    os.execve(python, [python, "-B", str(ROOT / "scripts/run_evo_recovery.py"), *argv, "--worker"], env)


def clients(args, stack):
    if args.mode == "native":
        return None, None
    strong = None if args.local_only else Client(os.environ["RECOVERY_RESPONSES_ENDPOINT"],
                                                 args.strong_model, responses=True)
    if args.qwen_gpu is None:
        url = os.environ["EVO_QWEN_ENDPOINT"]
    else:
        from core.evo_recovery.service import local_server
        url = stack.enter_context(local_server(args.qwen_gpu, args.qwen_model, args.output))
    local = Client(url, args.qwen_model)
    return local, strong or local


def run_case(args, folder, world, expert, local, strong):
    def make(dst):
        return Episode(dst, world, expert, local, strong, args)
    if args.mode != "pairs":
        return make(folder).run()
    primary = make(folder / "A")
    result = primary.run("A")
    point = primary.point
    draft = point["draft"]
    supported = set(draft["options"])
    if draft["physical"]:
        supported.add("E")
    skipped = {}
    for label in args.branches:
        if label not in supported:
            skipped[label] = ("unsupported_native_history" if label in "DFU" and "D" not in expert.options
                              else "missing_evidence_or_precondition")
            continue
        make(folder / label).run(label, point)
    save(folder / "branches.json", dict(prefix=point["prefix"], skipped=skipped))
    return result


def main():
    args = parse()
    if not args.worker:
        enter_environment(args)
    cfg, ds = cohort(args)
    if args.check:
        print(json.dumps(dict(version=VERSION, expert=args.expert, ids=args.ids, seed=args.seed,
                              data=cfg.habitat.dataset.data_path, budget=args.budget,
                              root=str(resource_root()), mode="CPU check")))
        return
    from core.evo_recovery.service import reserve, terminate
    signal.signal(signal.SIGTERM, terminate)
    with ExitStack() as stack:
        stack.enter_context(reserve(args.gpu, 16000 if args.expert == "asenavln" else 22000))
        run(args, cfg, ds, stack)


def run(args, cfg, ds, stack):
    import habitat
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    git = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    save(out / "launch.json", dict(vars(args), output=str(out), git=git, version=VERSION))
    source = out / "source"
    shutil.copytree(ROOT / "core/evo_recovery", source, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(__file__, source / Path(__file__).name)
    files = (["asenavln/rsi.py", "asenavln/vlnverse/adapter.py"] if args.expert == "asenavln"
             else ["streamvln/streamvln/streamvln_eval_rxr.py"])
    for name in files:
        shutil.copyfile(ROOT / "backbone" / name, source / Path(name).name)
    local, strong = clients(args, stack)
    expert = Experts(args.expert, args.seed)
    with habitat.Env(config=cfg, dataset=ds) as env:
        for episode in ds.episodes:
            world = World(env, episode, args.seed)
            folder = out / f"episode-{episode.episode_id}"
            result = run_case(args, folder, world, expert, local, strong)
            print(json.dumps({k: result[k] for k in ("episode_id", "steps", "success", "spl")}),
                  flush=True)


if __name__ == "__main__":
    main()
