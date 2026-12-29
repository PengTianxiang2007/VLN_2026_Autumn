"""One-shot cleanup for this Sol run and its two retained OpenNav100 supervisors."""
from datetime import datetime, timezone
from pathlib import Path
import fcntl
import json
import os
import select
import signal
import subprocess
import time
import traceback
from urllib.request import build_opener, ProxyHandler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
SHARED = ROOT / "outputs/deviation_progress/opennav100/run_20261211_online_01"
RECORD = OUT / "release-after-sol.json"


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    tmp = path.with_name(f".{path.name}.{os.getpid()}")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)


def now():
    return datetime.now(timezone.utc).isoformat()


def record(phase, **kwargs):
    state = dict(phase=phase, at=now(), watcher=os.getpid(), **kwargs)
    save(RECORD, state)
    print(json.dumps(state), flush=True)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def gpu_pids():
    data = subprocess.check_output(["nvidia-smi", "--query-compute-apps=pid",
                                    "--format=csv,noheader,nounits"], text=True, timeout=20)
    return {int(v) for v in data.splitlines() if v.strip().isdigit()}


def alive(fd):
    return not select.select([fd], [], [], 0)[0]


def idle(port):
    client = build_opener(ProxyHandler({}))
    with client.open(f"http://127.0.0.1:{port}/metrics", timeout=5) as res:
        metrics = res.read().decode().splitlines()
    for key in ("running", "waiting"):
        values = [float(row.split()[-1]) for row in metrics
                  if row.startswith("vllm:num_requests_" + key + "{")]
        if not values or any(values):
            return False
    return True


def run():
    config = read(OUT / "launch-resume-04.json")
    shared = read(SHARED / "status.json")
    service = read(OUT / "supervisor2/service.json")
    sol = config["pid"]
    check(sol == 3585716 and service["coordinator"] == sol, "Sol launch changed")
    check(shared["ports"] == config["qwen_ports"][:2] and
          shared["services"] == [2250267, 2250268], "Shared services changed")
    # Pin process identities before waiting so reused PIDs cannot receive signals.
    servers = {}
    for i, pid in enumerate(shared["services"]):
        proc = Path("/proc") / str(pid)
        port = shared["ports"][i]
        fd = os.pidfd_open(pid)
        args = (proc / "cmdline").read_bytes().decode().split("\0")
        check("vllm.entrypoints.openai.api_server" in args and
              args[args.index("--port")+1] == str(port) and
              args[args.index("--served-model-name")+1] == service["model"] and
              (proc / "fd/1").resolve() == SHARED / f"lane{i}/qwen.log" and
              os.getsid(pid) == pid, f"Cannot identify shared Qwen {pid}")
        servers[pid] = (fd, port)

    sessions = {sol, service["pid"], *servers}
    tracked = {}
    for pid in gpu_pids():
        try:
            sid = os.getsid(pid)
            if sid in sessions:
                tracked[pid] = (os.pidfd_open(pid), sid)
        except ProcessLookupError:
            pass
    details = dict(coordinator=sol, shared_services=list(servers), gpu_processes=sorted(tracked))
    record("waiting_for_completion", **details)
    # Sol writes its terminal transition after the ASENA workers and GPU 3 exit.
    with (OUT / "transition.lock").open("r") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        trans = read(OUT / "transition.json")
        status = read(OUT / "status.json")
        check(trans["pid"] == sol and trans["phase"] == status["phase"] == "completed"
              and status["round"] == status["rounds"] == config["rounds"] == 6
              and status["current"]["scored"] == 100, "Sol not finished, no signals sent")
        for n in range(1, 7):
            summary = read(OUT / f"round_{n}/summary.json")
            check(summary["phase"] == "round_complete" and summary["current"]["scored"] == 100,
                  f"Round {n} missing scores")
        check(read(SHARED / "status.json")["services"] == list(servers), "Service ownership changed")
        record("waiting_for_idle_services", **details)
        while True:
            try:
                if all(not alive(fd) or idle(port) for fd, port in servers.values()):
                    break
            except OSError:
                pass
            time.sleep(5)
        record("releasing", **details)
        for fd, _ in servers.values():
            if alive(fd):
                signal.pidfd_send_signal(fd, signal.SIGTERM)
        # Only escalate for pinned processes belonging to the two idle vLLM services.
        remaining = {pid: fd for pid, (fd, _) in servers.items()}
        remaining.update({pid: fd for pid, (fd, sid) in tracked.items() if sid in servers})
        for delay, sig in ((60, signal.SIGTERM), (15, signal.SIGKILL), (15, None)):
            deadline = time.monotonic() + delay
            while any(alive(fd) for fd in remaining.values()) and time.monotonic() < deadline:
                time.sleep(1)
            if sig:
                for fd in remaining.values():
                    if alive(fd):
                        signal.pidfd_send_signal(fd, sig)
        check(not any(alive(fd) for fd in remaining.values()), "Shared service still running")
        still_running = gpu_pids().intersection(tracked)
        check(not still_running, f"GPU workers still resident: {still_running}")
        usage = subprocess.check_output(["nvidia-smi", "--query-gpu=index,memory.used,memory.free",
                                         "--format=csv,noheader"], text=True, timeout=20)
        stamp = now()
        state = read(SHARED / "status.json")
        if state["services"] == list(servers) and state["phase"] == "completed_qwen_resident":
            save(OUT / "shared-before-release.json", state)
            state.update(phase="completed", retained_services=None, qwen_released_at=stamp,
                         qwen_released_pids=list(servers))
            save(SHARED / "status.json", state)
        save(OUT / "supervisor2/service.json", dict(service, phase="stopped", stopped_at=stamp))
        record("released", **details, completed_at=trans["at"], remaining_gpu_pids=[],
               gpu_index_used_free=usage.splitlines())


if __name__ == "__main__":
    with (OUT / "release-after-sol.lock").open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            run()
        except Exception:
            record("error", error=traceback.format_exc())
            raise
