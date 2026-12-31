"""Verify the V3-B snapshot or access its original evaluation in this repository."""

import argparse
import hashlib
import json
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def verify(files, compare_workspace=False):
    errors = []
    for local, info in files.items():
        paths = [HERE / local]
        if compare_workspace:
            paths.append(ROOT / info["source"])
        for path in paths:
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
                errors.append(str(path))
    if errors:
        raise SystemExit("以下文件缺失或与快照不一致\n" + "\n".join(errors))
    print(f"校验通过，共 {len(files)} 个快照文件。", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "status", "start"), nargs="?", default="check")
    args = parser.parse_args()
    manifest = json.loads((HERE / "manifest.json").read_bytes())
    run = ROOT / manifest["evaluation"]
    if args.action == "status":
        status = ROOT / "outputs" / run.relative_to(ROOT / "experiments") / "status.json"
        if not status.is_file():
            raise SystemExit(f"尚无本轮状态文件 {status}")
        print(status.read_text(encoding="utf-8"), end="")
        return
    verify(manifest["files"], compare_workspace=args.action == "start")
    if args.action == "start":
        os.chdir(ROOT)
        os.execl("/bin/bash", "bash", str(run / "start.sh"))


if __name__ == "__main__":
    main()
