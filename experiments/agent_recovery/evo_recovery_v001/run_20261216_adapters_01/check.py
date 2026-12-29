"""GPU adapter check on a short deterministic prefix. No monitor or network."""
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from core.paths import model_environment, model_python, model_root
from core.evo_recovery import ACTIONS
from core.evo_recovery.experts import Experts
from core.evo_recovery.habitat import cohort, World
from core.evo_recovery.memory import Trace, save
from scripts.evaluate import check_gpu


def main():
    name, card = sys.argv[1:3]
    if len(sys.argv) == 3:
        uuid = subprocess.check_output(["nvidia-smi", "-i", card, "--query-gpu=uuid",
                                        "--format=csv,noheader"], text=True).strip()
        path = str(model_python(name))
        os.chdir(model_root(name))
        os.execve(path, [path, "-B", str(Path(__file__).resolve()), name, card, "worker"],
                  model_environment(name, uuid))
    import habitat
    args = SimpleNamespace(expert=name, seed=100, benchmark="opennav100", budget=500, ids=["469"])
    cfg, ds = cohort(args)
    check_gpu(card, 22000)
    out = ROOT / "outputs" / Path(__file__).parent.relative_to(ROOT / "experiments") / name
    out.mkdir(parents=True, exist_ok=False)
    expert = Experts(name, 100)
    plans = []
    with habitat.Env(config=cfg, dataset=ds) as env:
        expert.env = env
        world = World(env, ds.episodes[0], 100)
        for probe in (False, True):
            trace = Trace(out / ("probes" if probe else "control"), 500)
            world.reset()
            trace.observe(world.image())
            source = expert.open(world.instruction, [], trace)
            arm = []
            for step in range(6):
                plan = source.propose(world.obs, step)
                arm.append(plan)
                if step == 1 and probe:
                    before = source.fingerprint()
                    for option in expert.options:
                        with expert.isolate():
                            instruction = world.instruction if option == "B" else world.instruction.strip() + " "
                            candidate = expert.open(instruction, [0] if option == "D" else [], trace)
                            prediction = candidate.propose(world.obs, step)
                            trace.event("probe", option=option, prediction=prediction)
                            candidate.close()
                        assert before == source.fingerprint()
                if step == 5 or plan["actions"][0] == "stop" or step > 1 and plan["generated"]:
                    break
                action = ACTIONS.index(plan["actions"][0])
                world.step(action)
                trace.observe(world.image(), "expert", action, step)
            source.close()
            plans.append(arm)
    assert len(plans[0]) >= 2 and plans[0] == plans[1]
    save(out / "matched.json", dict(expert=name, proposals=plans[0], probes=expert.options))
    print(name, "matched", len(plans[0]), "proposals", flush=True)


if __name__ == "__main__":
    main()
