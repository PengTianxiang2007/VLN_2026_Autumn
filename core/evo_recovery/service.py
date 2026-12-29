"""Optional one-run supervision service using the installed OpenNav Qwen runtime."""
from contextlib import contextmanager
import fcntl
import json
import os
import signal
import socket
import subprocess
import time
from urllib.request import ProxyHandler, build_opener

from core.paths import PROJECT_ROOT
from scripts.evaluate import check_gpu


@contextmanager
def reserve(gpu, minimum):
    with open(f"/tmp/vln_2026_gpu_{gpu}.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_gpu(gpu, minimum)
        yield


def terminate(signum, frame):
    raise SystemExit(128+signum)


@contextmanager
def local_server(card, model, output, *, kv_bytes=1610612736, max_seqs=1, startup_timeout=1200,
                 eager_read=False):
    """Never attach to, stop, or change the configuration of an existing service."""
    runtime = PROJECT_ROOT / ".runtime/rxr-online"
    opener = build_opener(ProxyHandler({}))
    with reserve(card, 35000), (output / "qwen.log").open("xb") as log:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            url = f"http://127.0.0.1:{sock.getsockname()[1]}/v1"
            port = sock.getsockname()[1]
        command = ["bash", "-ec", 'source ./qwen.env; export PATH="$QWEN_VENV/bin:$PATH"; exec "$QWEN_VENV/bin/python" -Bu '
                   '-m vllm.entrypoints.openai.api_server --model "$QWEN_MODEL" "$@"',
                   "evo-supervisor", "--served-model-name", model, "--host", "127.0.0.1",
                   "--port", str(port), "--dtype", "bfloat16", "--tensor-parallel-size", "1",
                   "--gpu-memory-utilization", "0.67", "--kv-cache-memory-bytes", str(kv_bytes),
                   "--max-model-len", "16384", "--max-num-seqs", str(max_seqs), "--cpu-offload-gb", "0",
                   "--max-num-batched-tokens", "4096", "--limit-mm-per-prompt", '{"image":8,"video":0}',
                   "--mm-processor-kwargs", '{"max_pixels":307200}', "--enforce-eager",
                   "--no-enable-log-requests", "--seed", "2", "--reasoning-parser", "qwen3",
                   "--chat-template", "codex_chat_template.jinja", "--skip-mm-profiling"]
        if eager_read:
            # Avoid competing mmap reads and prefetches on slow shared storage.
            command.extend(["--safetensors-load-strategy", "eager"])
        env = {k: v for k, v in os.environ.items() if k in
               ("HOME", "PATH", "LANG", "LD_LIBRARY_PATH", "CUDA_HOME", "TMPDIR")}
        env.update(CUDA_VISIBLE_DEVICES=str(card), CUDA_DEVICE_ORDER="PCI_BUS_ID", HF_HUB_OFFLINE="1",
                   TRANSFORMERS_OFFLINE="1", OMP_NUM_THREADS="4")
        previous = signal.signal(signal.SIGTERM, terminate)
        proc = subprocess.Popen(command, cwd=runtime, env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            deadline = time.monotonic()+startup_timeout
            while proc.poll() is None and time.monotonic() < deadline:
                try:
                    with opener.open(url+"/models", timeout=2) as response:
                        if any(item["id"] == model for item in json.load(response)["data"]):
                            break
                except OSError:
                    pass
                time.sleep(2)
            else:
                raise RuntimeError("Supervision service failed. See qwen.log")
            yield url+"/chat/completions"
        finally:
            signal.signal(signal.SIGTERM, previous)
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
