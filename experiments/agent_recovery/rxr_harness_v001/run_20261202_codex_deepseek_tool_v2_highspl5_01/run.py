"""Stage Tool v2 under the native RxR Codex controller and replay the five frozen cases."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
PREVIOUS = HERE.parent / "run_20261202_codex_deepseek_highspl5_01" / "run.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rxr-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--gpu", required=True, type=int)
    args = parser.parse_args()
    ref, out = args.rxr_root.resolve(strict=True), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    runtime = out / "tool_v2_source"
    files = {name: ref / name for name in (
        "scripts/run_rxr_recovery.py", "scripts/run_rxr30_ablation.py",
        "scripts/run_rxr_checkpoint_recovery.py", "core/codex_client.py")}
    # The historical Codex controller resolves this MCP entry point relative to its own source.
    files["scripts/vlnverse_robot_mcp.py"] = PROJECT / "scripts/rxr_robot_mcp_v2.py"
    for name in ("scripts", "core"):
        package = runtime / name
        package.mkdir(parents=True)
        (package / "__init__.py").touch()
    for name, src in files.items():
        shutil.copyfile(src, runtime / name)
    shutil.copyfile(__file__, runtime / "run_tool_v2.py")
    shutil.copyfile(PREVIOUS, runtime / "run_batch.py.snapshot")
    manifest = dict(tool_version="Tool v2", model="deepseek-flash", controller="Codex",
                    seed=100, movement_budget=300, gpu=args.gpu, parallel_episodes=5,
                    reference_worktree=str(ref), reference_head=subprocess.check_output(
                        ["git", "-C", str(ref), "rev-parse", "HEAD"], text=True).strip(),
                    sha256={str(p.relative_to(runtime)):hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in runtime.rglob("*") if p.is_file()})
    (out / "tool_version.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return subprocess.call([sys.executable, "-Bu", str(PREVIOUS), "--rxr-root", str(runtime),
                            "--gpu", str(args.gpu), "--output", str(out / "cases")])


if __name__ == "__main__":
    sys.exit(main())
