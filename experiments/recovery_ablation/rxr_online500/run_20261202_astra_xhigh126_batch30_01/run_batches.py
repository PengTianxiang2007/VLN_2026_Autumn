"""Run one frozen Habitat/Codex recovery queue at a time, in manifest order."""
import json
import os
from pathlib import Path
import runpy
import sys

def main():
    out = Path(sys.argv[1]).resolve()
    run = json.loads((out / "manifest.json").read_bytes())
    driver = runpy.run_path(run["driver"])
    read, save = driver["robot"].read, driver["robot"].save
    completed = []
    scores = {}
    skipped = []
    batch_name = None

    def status(phase):
        values = list(scores.values())
        save(out / "status.json", dict(phase=phase, utc=driver["pilot"].stamp(),
             supervisor=os.getpid(), batch=batch_name, completed_batches=completed,
             current_status=f"{batch_name}/status.json" if batch_name else None,
             scored_in_completed_batches=len(values), technical_skips_in_completed_batches=skipped,
             current_in_completed_batches=driver["metrics"](values),
             original_in_completed_batches=driver["metrics"]([v["original"] for v in values])))

    try:
        for batch_name in run["batches"]:
            folder = out / batch_name
            status("running")
            driver["schedule"](folder)
            state = read(folder / "status.json")
            arm = state["arms"]["full"]
            count = len(read(folder / "manifest.json")["cases"])
            if (state["phase"] != "completed" or arm["active"] or arm["queued"] or
                    arm["current"]["scored"] + len(arm["technical_skips"]) != count):
                raise RuntimeError(f"Incomplete batch {batch_name}")
            for path in folder.glob("full/*/score.json"):
                row = read(path)
                if row["episode_id"] in scores:
                    raise RuntimeError(f"Duplicate episode {row['episode_id']}")
                scores[row["episode_id"]] = row
            skipped.extend(arm["technical_skips"])
            completed.append(batch_name)
        batch_name = None
        status("completed")
    except BaseException:
        status("interrupted")
        raise

if __name__ == "__main__":
    main()
