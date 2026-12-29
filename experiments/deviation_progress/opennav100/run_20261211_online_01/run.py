"""Run two independent OpenNav100 navigation and online-supervision lanes."""
import fcntl
import gzip
import json
import os
from contextlib import ExitStack
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = ROOT.parents[2]
RUNTIME = BASE / "envs/runtime/rxr-online"
ARCHIVE = BASE / "codex/worktrees/vln-rxr-online-e3c1c5b"
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
ASSETS = BASE / "resources/assets/StreamVLN/opennav100"
sys.path.insert(0, str(RUNTIME))
from launch import build_command, ready, service_command, stop


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2))
    tmp.replace(path)


def prepare():
    rows = json.loads((ASSETS / "episodes.json").read_bytes())["episodes"]
    with gzip.open(ASSETS / "rand100.json.gz") as f:
        dataset = json.load(f)["episodes"]
    with gzip.open(ASSETS / "rand100_gt.json.gz") as f:
        gt = json.load(f)
    ids = {str(row["episode_id"]) for row in rows}
    assert len(ids) == len(rows) == len(dataset) == 100
    assert ids == set(gt) == {str(ep["episode_id"]) for ep in dataset}
    backbone = ROOT / "backbone/streamvln"
    for name, target in [("data", backbone/"data"), ("google/siglip-so400m-patch14-384",
                         BASE/"resources/models/siglip-so400m-patch14-384")]:
        link = OUT / name
        link.parent.mkdir(exist_ok=True)
        if not link.exists():
            link.symlink_to(target)
    cfg = (backbone/"config/vln_r2r.yaml").read_text().replace("data/datasets/r2r/{split}/{split}.json.gz", str(ASSETS/"rand100.json.gz"))
    (OUT/"vln_r2r.yaml").write_text(cfg)
    # Keep the frozen asynchronous evaluator, adapting its RxR-specific metadata to R2R.
    source = (RUNTIME/"evaluator/streamvln_eval_rxr.py").read_text()
    for old, new in [('"_guide.json.gz", "_guide_gt.json.gz"', '".json.gz", "_gt.json.gz"'),
                     ('episode.episode_id not in selected_ids', 'str(episode.episode_id) not in selected_ids'),
                     ('episode.info["language"]', 'episode.info.get("language", "en")')]:
        assert source.count(old) == 1
        source = source.replace(old, new)
    (OUT/"eval_r2r_online.py").write_text(source)
    capture = (RUNTIME/"evaluator/rxr_capture.py").read_text()
    capture = capture.replace('from PIL import Image', 'import numpy as np\nfrom PIL import Image')
    capture = capture.replace('state = env.sim.get_agent_state()', 'depth = f"{step:04d}.depth.npy"\n        np.save(self.directory / depth, observations["depth"], allow_pickle=False)\n        state = env.sim.get_agent_state()')
    (OUT/"rxr_capture.py").write_text(capture.replace('rgb=name, pose=', 'rgb=name, depth=depth, pose='))
    for lane in range(2):
        folder = OUT / f"lane{lane}"
        folder.mkdir(exist_ok=True)
        save(folder/"manifest.json", {"episodes": rows[lane::2]})
    return ids


def run(stack):
    ids = prepare()
    stats = subprocess.check_output(["nvidia-smi","--query-gpu=index,uuid,memory.free","--format=csv,noheader,nounits"], text=True)
    available = sorted((line.split(", ") for line in stats.splitlines()), key=lambda v:int(v[2]), reverse=True)
    devices = []
    for minimum in (34500,34500,22000,22000):
        for item in available.copy():
            available.remove(item)
            if int(item[2]) < minimum:
                raise RuntimeError(f"Need GPU with {minimum} MiB free")
            lock = stack.enter_context(open(f"/tmp/vln_2026_gpu_{item[0]}.lock","a"))
            try:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            devices.append(item)
            break
        else:
            raise RuntimeError("Insufficient available GPUs")
    def start(command, env, cwd, log):
        stream = stack.enter_context(log.open("ab"))
        proc = subprocess.Popen(command, env=env, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, start_new_session=True)
        stack.callback(stop, proc)
        return proc
    services, workers, ports = [], [], []
    for lane, (gpu, uuid, _) in enumerate(devices[:2]):
        folder = OUT / f"lane{lane}"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        ports.append(port)
        cmd = service_command(port)
        for flag,value in [("--gpu-memory-utilization","0.67"),("--max-model-len","16384"),("--limit-mm-per-prompt",'{"image":8,"video":0}')]:
            cmd[cmd.index(flag)+1] = value
        cmd += ["--kv-cache-memory-bytes","1610612736"]
        config = json.loads((RUNTIME/"config.json").read_bytes())
        config["endpoint"] = f"http://127.0.0.1:{port}/v1/chat/completions"
        for filename in config["prompts"].values():
            shutil.copyfile(RUNTIME/filename,folder/filename)
        save(folder/"config.json", config)
        env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=gpu, OMP_NUM_THREADS="4")
        command = ["bash","-c",'source "$1"; shift; export PATH="$QWEN_VENV/bin:$PATH"; exec "$@"',"qwen",str(RUNTIME/"qwen.env"),*cmd]
        services.append(start(command, env, RUNTIME, folder/"qwen.log"))
    state = dict(devices=devices, ports=ports, services=[p.pid for p in services], source=(ASSETS/"source.txt").read_text().strip())
    save(OUT/"status.json", dict(state, phase="loading_qwen"))
    while not all(ready(p,config["model"]) for p in ports):
        if any(p.poll() is not None for p in services):
            raise RuntimeError("Qwen startup failed")
        time.sleep(2)
    for lane,(gpu,uuid,_) in enumerate(devices[2:]):
        folder = OUT / f"lane{lane}"
        args = SimpleNamespace(backbone="streamvln",benchmark="r2r",gpu=int(gpu),sim_gpu=None,mode="physical",resume=None,episodes=0,output=str(folder))
        cmd,env,_,_ = build_command(args)
        cmd[cmd.index("streamvln/streamvln_eval.py")] = str(OUT/"eval_r2r_online.py")
        cmd[cmd.index("--habitat_config_path")+1] = str(OUT/"vln_r2r.yaml")
        cmd += ["--capture_manifest",str(folder/"manifest.json"),"--paired_timing_seed","100","--qwen_supervision",str(folder/"config.json")]
        paths = env["PYTHONPATH"].split(os.pathsep)
        paths.insert(paths.index(str(ROOT)), str(ARCHIVE))
        env.update(PYTHONPATH=os.pathsep.join(paths),CUDA_VISIBLE_DEVICES=uuid,CUDA_DEVICE_ORDER="PCI_BUS_ID")
        workers.append(start(cmd,env,OUT,folder/"navigation.log"))
    state["workers"] = [p.pid for p in workers]
    save(OUT/"status.json", dict(state, phase="navigating"))
    finished = set()
    while len(finished)<2:
        for lane,worker in enumerate(workers):
            if lane in finished:
                continue
            if worker.poll() == 0:
                finished.add(lane)
                stop(services[lane])
            elif worker.poll() is not None or services[lane].poll() is not None:
                raise RuntimeError(f"Lane {lane} failed; see navigation.log and qwen.log")
        time.sleep(2)
    results = [json.loads(line) for lane in range(2) for line in (OUT/f"lane{lane}/result.json").read_text().splitlines()]
    assert len(results)==100 and {str(r["episode_id"]) for r in results}==ids
    save(OUT/"summary.json", dict(scored=100, successes=sum(r["success"] for r in results), mean_spl=sum(r["spl"] for r in results)/100))
    save(OUT/"status.json",dict(state,phase="completed"))


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    with ExitStack() as stack:
        lock = stack.enter_context((OUT/"run.lock").open("a"))
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            run(stack)
        except Exception as exc:
            save(OUT/"status.json",dict(phase="failed",reason=repr(exc)))
            raise
