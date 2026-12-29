"""Summarize v001 scores, optionally scoring the blinded local goals offline."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.evo_recovery.evaluation import report
from core.evo_recovery.memory import save
from core.evo_recovery.models import Client


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    p.add_argument("--baseline", type=Path, help="Matching v001 native run for online comparison")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--judge", choices=["local", "responses"], help="Explicit opt-in to send RGB clips")
    p.add_argument("--model")
    p.add_argument("--qwen-gpu", type=int, help="Temporary supervisor for --judge local")
    args = p.parse_args()
    if args.qwen_gpu is not None and args.judge != "local":
        p.error("--qwen-gpu is for --judge local")
    args.output.mkdir(parents=True, exist_ok=False)
    with ExitStack() as stack:
        evaluate(args, stack)


def evaluate(args, stack):
    judge = None
    if args.judge == "local":
        model = args.model or "route53-qwen27b"
        if args.qwen_gpu is not None:
            from core.evo_recovery.service import local_server
            url = stack.enter_context(local_server(args.qwen_gpu, model, args.output))
        else:
            url = os.environ["EVO_QWEN_ENDPOINT"]
        judge = Client(url, model)
    elif args.judge == "responses":
        judge = Client(os.environ["RECOVERY_RESPONSES_ENDPOINT"], args.model or "gpt-6.1-terra",
                       responses=True)
    with (args.output / "judge.jsonl").open("x") as log:
        result = report(args.run, args.baseline, judge, log)
    save(args.output / "report.json", result)
    print(json.dumps(result["results"], indent=2))


if __name__ == "__main__":
    main()
