"""OpenNav100 ASENA RSI v2, with a selectable harness and starting bank."""
import argparse
import json
from functools import partial
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
GROUP = Path("agent_recovery/opennav100")
sys.path.insert(0, str(ROOT / "experiments" / GROUP / "run_20261212_asena_rsi6"))
from asena_run import BASELINE, rsi
from core.rsi_harness import run_responses
from core.recovery_responses import ResponsesTools

CODEX_TIER = rsi.terra.TIER


def parse():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harness", choices=["responses", "codex"], default="responses")
    parser.add_argument("--responses-endpoint", default=os.getenv("RECOVERY_RESPONSES_ENDPOINT"))
    parser.add_argument("--bank", type=Path, help="Path to a published WN directory. Default: clean W0")
    parser.add_argument("--rounds", type=int, default=1, help="Number of rounds after the starting bank")
    parser.add_argument("--run-id", required=True, help="Unique output name. Reuse to resume.")
    parser.add_argument("--max-recovery", type=int, default=20)
    parser.add_argument("--qwen-endpoints", nargs=2, help="Override the two existing Qwen chat endpoints")
    parser.add_argument("--check", action="store_true", help="Offline validation only, no workers or API calls")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run_id) or args.rounds < 1:
        parser.error("Expected a simple run id and a positive round count")
    if args.harness == "responses" and not args.check:
        url = args.responses_endpoint
        if not url or not os.getenv("RECOVERY_API_KEY"):
            parser.error("Set RECOVERY_API_KEY and RECOVERY_RESPONSES_ENDPOINT")
        if urlsplit(url).query or urlsplit(url).fragment:
            parser.error("Use an endpoint without query parameters or fragments")
        ResponsesTools(url)
    return args


def validate_bank(path):
    if not path:
        return 0, rsi.CLEAN_W0
    if not re.fullmatch(r"W(0|[1-9][0-9]*)", path.name):
        raise ValueError("Expected a WN directory")
    number = int(path.name[1:])
    digest = rsi.CLEAN_W0
    for index in range(number + 1):
        bank = path.parent / f"W{index}"
        meta = rsi.read(bank / "revision.json")
        if index and (meta["policy"] != rsi.POLICY or meta["parent"] != digest):
            raise ValueError(f"Incompatible lineage at {bank}")
        digest = rsi.bank_hash(bank / "files")
        if meta["version"] != index or digest != meta["sha256"] or (index == 0 and digest != rsi.CLEAN_W0):
            raise ValueError(f"Invalid bank at {bank}")
    return number, digest


def configure(args):
    # Spawn imports the entry point before initializing the persistent worker.
    out = ROOT / "outputs" / GROUP / ("harness_" + args.run_id)
    rsi.OUT = rsi.full.OUT = rsi.queue.OUT = rsi.terra.OUT = rsi.rounds.OUT = out
    # The queue and the optional Improver share this service tier.
    rsi.terra.TIER = "default" if args.harness == "responses" else CODEX_TIER
    runner = None
    if args.harness == "responses":
        rsi.queue.RESPONSES_ENDPOINT = args.responses_endpoint
        runner = partial(run_responses, endpoint=args.responses_endpoint)
    else:
        rsi.queue.RESPONSES_ENDPOINT = None
    rsi.queue.control = partial(rsi.control, navigator="ASENA-VLN-4B", runner=runner,
                                model=rsi.queue.MODEL, effort=rsi.queue.EFFORT, service_tier=rsi.terra.TIER)
    return runner


def prepare(args, number, digest):
    out = rsi.OUT
    marker = out / "harness.json"
    config = dict(harness=args.harness, model=rsi.queue.MODEL, effort=rsi.queue.EFFORT,
                  service_tier=rsi.terra.TIER, endpoint=rsi.queue.RESPONSES_ENDPOINT, start_bank=f"W{number}", sha256=digest,
                  source=str(args.bank.resolve()) if args.bank else None)
    if marker.exists():
        previous = rsi.read(marker)
        previous.setdefault("service_tier", CODEX_TIER)  # Older manifests inherited the Codex tier.
        if previous != config:
            raise ValueError("Harness, service tier or starting memory changed. Choose a new --run-id")
    elif any(p.name != "queue.lock" for p in out.iterdir()):
        raise ValueError("Unrecognized output directory")
    else:
        rsi.save(out / "policy.json", dict(policy=rsi.POLICY))
        rsi.save(marker, config)
    rows = rsi.prepare_run()
    # Preserve version numbers, including the original revision chain, without
    # importing model transcripts, old scores or any previous navigation attempts.
    for i in range(1, number + 1):
        dest = rsi.rounds.version(i)
        if not dest.exists():
            src = args.bank.parent / dest.name
            stage = Path(tempfile.mkdtemp(dir=dest.parent))
            shutil.copytree(src / "files", stage / "files")
            shutil.copyfile(src / "revision.json", stage / "revision.json")
            stage.rename(dest)
        rsi.check_bank(i)
    if rsi.check_bank(number) != digest:
        raise ValueError("Starting bank mismatch")
    cohort = out / "cohort.json"
    rsi.save(cohort, dict(rsi.read(cohort), initial_bank=f"W{number}"))
    if args.qwen_endpoints:
        for i, url in enumerate(args.qwen_endpoints):
            path = out / f"supervisor{i}/config.json"
            rsi.save(path, dict(rsi.read(path), endpoint=url))
    if not (out / f"round_{number + args.rounds}/summary.json").exists():
        opener = build_opener(ProxyHandler({}))
        for i in range(2):
            cfg = rsi.read(out / f"supervisor{i}/config.json")
            url = cfg["endpoint"].removesuffix("/chat/completions") + "/models"
            try:
                with opener.open(url, timeout=4) as response:
                    models = [entry["id"] for entry in json.load(response)["data"]]
            except (OSError, ValueError, KeyError) as exc:
                raise RuntimeError(f"Qwen lane {i} unavailable. Check --qwen-endpoints") from exc
            if cfg["model"] not in models:
                raise RuntimeError(f"Qwen lane {i} does not serve {cfg['model']}")
    return rows


def main(args):
    number, digest = validate_bank(args.bank)
    if not rsi.read(BASELINE / "validation.json")["passed"]:
        raise ValueError("Invalid ASENA baseline")
    runner = configure(args)
    target = number + args.rounds
    print(f"{args.harness} {rsi.queue.MODEL} {rsi.queue.EFFORT} tier={rsi.terra.TIER} W{number} {digest} "
          f"rounds {number+1}..{target} -> {rsi.OUT}", flush=True)
    if args.check:
        return
    rsi.full.ROUNDS = target
    rsi.main(total_rounds=target, start_bank=number, runner=runner, max_recovery=args.max_recovery,
             setup=partial(prepare, args, number, digest))


if __name__ == "__main__":
    main(parse())
elif __name__ == "__mp_main__":
    configure(parse())
