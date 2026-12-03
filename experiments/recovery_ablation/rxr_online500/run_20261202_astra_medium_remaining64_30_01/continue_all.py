"""Dispatch all outstanding cases while adopting this run's existing workers."""
from collections import deque
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import signal
from threading import Thread
import time

from .continue05 import DRIVER, OUT, LiveWorker, argv, batch, read, save

SLOTS = 28
RECORD = OUT / "concurrency_all.json"
PRIOR_MODULE = __package__ + ".continue05"


def run():
    status = read(OUT / "status.json")
    old_pid = status["supervisor"]
    if status["phase"] != "running" or argv(old_pid)[-2:] != ["-m", PRIOR_MODULE]:
        raise RuntimeError("Could not identify the running five-slot supervisor")
    children = {}
    committed = False

    with ExitStack() as descriptors:
        old_fd = os.pidfd_open(old_pid)
        descriptors.callback(os.close, old_fd)

        def retire():
            for worker in children.values():
                worker.wait()
            signal.pidfd_send_signal(old_fd, signal.SIGKILL)

        def restore(pending, scores, running):
            nonlocal committed
            signal.pidfd_send_signal(old_fd, signal.SIGSTOP)
            limit = time.monotonic() + 5
            proc = Path("/proc") / str(old_pid)
            while proc.joinpath("stat").read_text().rsplit(") ", 1)[-1][0] != "T":
                if time.monotonic() >= limit:
                    raise TimeoutError("The prior supervisor did not pause")
                time.sleep(0.02)

            registered = read(OUT / "status.json")["arms"]["full"]["active"]
            direct = {int(pid) for pid in proc.joinpath("task", str(old_pid), "children").read_text().split()}
            for pid in set(registered.values()) | direct:
                args = argv(pid)
                if not any(args) or args[-2:] == ["-m", PRIOR_MODULE]:
                    continue
                folder = Path(args[-1])
                if args[-3:-1] != [str(DRIVER), "worker"] or folder.parent.parent != OUT / "full":
                    raise RuntimeError(f"Unexpected process {pid} in the prior queue")
                worker = LiveWorker(pid, folder)
                descriptors.callback(os.close, worker.fd)
                case = folder.parent.name
                if case in children:
                    raise RuntimeError(f"Duplicate worker for {case}")
                children[case] = worker

            queue = deque()
            for row in read(OUT / "manifest.json")["cases"]:
                case = row["case"]
                base = OUT / "full" / case
                worker = children.get(case)
                if worker is not None and worker.poll() is None:
                    running["full", case] = worker, 1, worker.folder
                    continue
                score = base / "score.json"
                if not score.is_file():
                    results = sorted(base.glob("attempt_*/result.json"))
                    if results:
                        result = results[-1]
                        save(score, dict(read(result), attempt=int(result.parent.name.split("_")[-1])))
                if score.is_file():
                    data = read(score)
                    if str(data["episode_id"]) != str(row["episode_id"]):
                        raise ValueError(f"Episode ID mismatch for {case}")
                    scores["full"][case] = data
                else:
                    queue.append((case, 1))
            if len(queue) + len(running) > SLOTS:
                raise ValueError("More than 28 cases remain")
            pending["full"] = queue
            save(RECORD, dict(utc=batch.pilot.stamp(), slots=SLOTS, original_supervisor=old_pid,
                              supervisor=os.getpid(), continued=[case for _, case in running],
                              pending=[case for case, _ in queue], scored=len(scores["full"])))
            retirement.start()
            committed = True

        retirement = Thread(target=retire, name="retire-five-slot-supervisor")
        try:
            batch.schedule(OUT, slots=SLOTS, restore=restore, worker_script=DRIVER)
        finally:
            if committed:
                retirement.join()
            else:
                signal.pidfd_send_signal(old_fd, signal.SIGCONT)


if __name__ == "__main__":
    with (OUT / "concurrency_all.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if RECORD.exists():
            raise SystemExit("The all-remaining handover is already recorded")
        run()
