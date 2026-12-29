"""Manage just the third Qwen server. The existing two servers are shared."""
import fcntl
import importlib.util
import os
import shutil
import socket
import subprocess
import time
from urllib.parse import urlsplit

from prepare import read, save

NAV_GPUS = (2, 0, 1)
QWEN_GPUS = (7, 5, 3)
RECOVERY_GPUS = (4, 6)


def start(stack, out, runtime):
    spec = importlib.util.spec_from_file_location("opennav_qwen_launcher", runtime / "launch.py")
    launch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launch)
    gpu = QWEN_GPUS[2]
    lock = stack.enter_context(open(f"/tmp/vln_2026_gpu_{gpu}.lock", "a"))
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    free = int(subprocess.check_output(["nvidia-smi", "-i", str(gpu), "--query-gpu=memory.free",
                                        "--format=csv,noheader,nounits"], text=True))
    if free < 35000:
        raise RuntimeError(f"Insufficient free memory on GPU {gpu} for Qwen: {free} MiB")
    base = out / "supervisor0"
    config = read(base / "config.json")
    for i in range(2):
        current = read(out / f"supervisor{i}/config.json")
        if current["model"] != config["model"] or not launch.ready(urlsplit(current["endpoint"]).port, config["model"]):
            raise RuntimeError(f"Shared Qwen lane {i} unavailable")
    dest = out / "supervisor2"
    dest.mkdir(exist_ok=True)
    for name in config["prompts"].values():
        shutil.copyfile(base / name, dest / name)
    if not (dest / "source").exists():
        (dest / "source").symlink_to(runtime / "source")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    # Same runtime, model, context length, KV size and concurrency as the first two lanes.
    cmd = launch.service_command(port)
    for flag, value in [("--gpu-memory-utilization", "0.67"), ("--max-model-len", "16384"),
                        ("--limit-mm-per-prompt", '{"image":8,"video":0}')]:
        cmd[cmd.index(flag)+1] = value
    cmd += ["--kv-cache-memory-bytes", "1610612736"]
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=str(gpu), OMP_NUM_THREADS="4")
    cmd = ["bash", "-c", 'source "$1"; shift; export PATH="$QWEN_VENV/bin:$PATH"; exec "$@"',
           "qwen", str(runtime / "qwen.env"), *cmd]
    log = stack.enter_context((dest / "qwen.log").open("ab"))
    service = subprocess.Popen(cmd, cwd=runtime, env=env, stdout=log, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL, start_new_session=True)
    stack.callback(launch.stop, service)
    info = dict(pid=service.pid, gpu=gpu, port=port, model=config["model"], coordinator=os.getpid())
    save(dest / "service.json", dict(info, phase="loading"))
    deadline = time.monotonic() + 600
    while not launch.ready(port, config["model"]):
        if service.poll() is not None or time.monotonic() > deadline:
            raise RuntimeError("Third Qwen failed to start. See supervisor2/qwen.log")
        time.sleep(2)
    save(dest / "config.json", dict(config, endpoint=f"http://127.0.0.1:{port}/v1/chat/completions"))
    save(dest / "service.json", dict(info, phase="ready"))
    print(f"Third Qwen is ready on GPU {gpu}, port {port}.", flush=True)
    return service
