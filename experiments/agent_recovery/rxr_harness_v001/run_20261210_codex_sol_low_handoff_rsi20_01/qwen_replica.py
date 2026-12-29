"""Add a second local supervisor to the running experiment at segment boundaries."""
from contextlib import ExitStack
from datetime import datetime, timezone
import fcntl
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

import psutil

from prepare import BASE, HERE, OUT, RUNTIME, read, save


def now():
    return datetime.now(timezone.utc).isoformat()


def queue_alive():
    with (OUT / "queue.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


def event(folder, kind, **values):
    with (folder / "routing.jsonl").open("a") as stream:
        stream.write(json.dumps(dict(at=now(), kind=kind, **values)) + "\n")


class Router(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def route(self):
        if self.path not in ("/v1/chat/completions", "/v1/models"):
            self.send_error(404)
            return
        server = self.server
        try:
            pid = read(OUT / "lane_5.json")["pid"]
            on_five = any(c.laddr.port == self.client_address[1] and c.raddr
                          and c.raddr.port == server.server_port
                          for c in psutil.Process(pid).net_connections(kind="tcp"))
        except (KeyError, OSError, psutil.Error):
            on_five = False
        port = server.replica_port if on_five and server.replica_ready else server.primary_port
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=180)
        try:
            connection.request(self.command, self.path, body=body, headers={"Content-Type": "application/json"})
            upstream = connection.getresponse()
            data = upstream.read()
            self.send_response(upstream.status)
            self.send_header("Content-Type", upstream.getheader("Content-Type", "application/json"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            event(server.folder, "response", lane=5 if on_five else 7, port=port, status=upstream.status,
                  path=self.path)
        except (OSError, http.client.HTTPException) as exc:
            event(server.folder, "request_error", port=port, error=str(exc))
            self.send_error(502)
        finally:
            connection.close()

    do_GET = do_POST = route


def stop(proc):
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=35)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()


def ready(port, model):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request("GET", "/v1/models")
        response = connection.getresponse()
        return response.status == 200 and model in [m["id"] for m in json.load(response)["data"]]
    except (ValueError, OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def serve(primary, offload):
    original = read(primary / "config.json")
    cfg = primary / "config.json"
    folder = Path(tempfile.mkdtemp(prefix="gpu3-", dir=OUT))
    with ExitStack() as stack:
        gpu_lock = stack.enter_context(open("/tmp/vln_2026_gpu_3.lock", "a"))
        fcntl.flock(gpu_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        free = int(subprocess.check_output(["nvidia-smi", "-i", "3", "--query-gpu=memory.free",
                                            "--format=csv,noheader,nounits"], text=True).strip())
        if free < (11500 if offload else 33500):
            raise RuntimeError(f"GPU 3 has {free} MiB available")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        spec = read(primary / "service.json")["command"]
        spec[spec.index("--port") + 1] = str(port)
        if not offload:
            begin = spec.index("--offload-backend")
            del spec[begin:spec.index("--kv-cache-memory-bytes")]
            spec[spec.index("--gpu-memory-utilization") + 1] = "0.67"
        save(folder / "service.json", dict(started=now(), primary=primary.name, gpu=3, free_mib=free,
                                          port=port, command=spec, offload=offload))
        shutil.copyfile(__file__, folder / "qwen_replica.py")
        clean = {k:v for k,v in os.environ.items() if "proxy" not in k.lower()
                 and k not in ("PYTHONPATH","VIRTUAL_ENV","OPENAI_API_KEY","MODELSCOPE_API_TOKEN","HF_TOKEN")}
        clean.update(CUDA_VISIBLE_DEVICES="3", CUDA_DEVICE_ORDER="PCI_BUS_ID", HF_HUB_OFFLINE="1",
                     TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false", OMP_NUM_THREADS="4")
        command = ["bash","-c",'source "$1"; shift; export PATH="$QWEN_VENV/bin:$PATH"; exec "$@"',
                   "qwen",str(RUNTIME / "qwen.env"),*spec]
        log = stack.enter_context((folder / "qwen.log").open("xb"))
        proc = subprocess.Popen(command, cwd=RUNTIME, env=clean, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        stack.callback(stop, proc)
        event(folder, "loading", pid=proc.pid)
        while queue_alive() and not ready(port, original["model"]):
            if proc.poll() is not None:
                raise RuntimeError(f"Replica exited with {proc.returncode}. See {folder}")
            time.sleep(3)
        if not queue_alive():
            return
        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Router))
        server.folder, server.replica_port, server.replica_ready = folder, port, True
        server.primary_port = urlsplit(original["endpoint"]).port
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        stack.callback(server.shutdown)
        routed = dict(original, endpoint=f"http://127.0.0.1:{server.server_port}/v1/chat/completions")
        save(folder / "original_client.json", original)
        save(folder / "routed_client.json", routed)
        stack.callback(save, cfg, original)
        save(cfg, routed)
        event(folder, "routes_enabled", gpu5=port, gpu7=server.primary_port, router=server.server_port)
        # A segment caches its endpoint. Keep the same router when the replica fails.
        while queue_alive() and read(OUT / "status.json").get("phase") != "completed":
            if proc.poll() is not None and server.replica_ready:
                server.replica_ready = False
                event(folder, "replica_exited", code=proc.returncode)
                print(now(), "GPU 3 exited, router is serving via the primary", folder, flush=True)
            time.sleep(5)
        event(folder, "queue_ended")


def main():
    if sys.argv[1:] == ["start"]:
        with (OUT / "replica.log").open("ab") as log:
            proc = subprocess.Popen([sys.executable, "-Bu", __file__], cwd=HERE, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print(proc.pid)
        return
    with (OUT / "replica.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        failures = 0
        while read(OUT / "status.json").get("phase") != "completed":
            if queue_alive():
                primary = max(OUT.glob("service-*/service.json"), key=lambda p:p.stat().st_mtime).parent
                endpoint = urlsplit(read(primary / "config.json")["endpoint"])
                if ready(endpoint.port, read(primary / "config.json")["model"]):
                    try:
                        serve(primary, offload=failures > 0)
                        failures = 0
                    except (RuntimeError, OSError) as exc:
                        failures += 1
                        print(now(), str(exc), flush=True)
            time.sleep(15)


if __name__ == "__main__":
    os.umask(0o077)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    main()

