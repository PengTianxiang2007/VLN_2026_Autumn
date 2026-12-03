"""Parallel offline review, one chronological progress chain per frozen episode."""
import base64
import json
import os
import shutil
import signal
import subprocess
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from queue import Empty, Queue
from time import perf_counter, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request

from ..run_20261201_prefix_c19_c23_01 import run as prior

HERE = Path(__file__).resolve().parent
ROOT = prior.ROOT
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
FROZEN = OUT.parent / "run_20261201_simple_segment_rxr30_01" / "plan.json"
SERVICES = ROOT / "outputs/model_services"
NEW_SERVER = SERVICES / "qwen27b_gpu0_prefix_dual30_01/server.json"
save, read = prior.save, prior.read


def judge(cfg, prompt, instruction, progress, capture, frames):
    start = perf_counter()
    context = dict(original_instruction=instruction, completed_instruction_at_start=progress)
    content = [dict(type="text", text=json.dumps(context, ensure_ascii=False))]
    images = []
    for frame in frames:
        data = (capture / f"{frame:04d}.png").read_bytes()
        images.append(dict(frame=frame, sha256=sha256(data).hexdigest()))
        url = "data:image/png;base64," + base64.b64encode(data).decode()
        content.append(dict(type="image_url", image_url=dict(url=url)))
    _, *rules = prior.prefix_grammar(instruction, progress).splitlines()
    root = 'root ::= "偏航" | ' + json.dumps(progress, ensure_ascii=False) + ' p0'
    body = dict(model=cfg["model"], seed=cfg["seed"], temperature=0, max_tokens=512,
                structured_outputs=dict(grammar="\n".join([root, *rules])),
                chat_template_kwargs=dict(enable_thinking=False),
                messages=[dict(role="system", content=prompt), dict(role="user", content=content)])
    req = Request(cfg["endpoint"], data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    sent = perf_counter()
    for attempt in range(2):
        try:
            with prior.OPENER.open(req, timeout=360) as response:
                raw = json.load(response)
            break
        except (TimeoutError, URLError) as exc:
            if attempt or isinstance(exc, HTTPError) and exc.code not in (429, 502, 503, 504):
                raise
            sleep(2)
    received = perf_counter()
    choice = raw["choices"][0]
    answer = choice["message"]["content"]
    if answer is None and progress == "" and not choice["message"].get("reasoning") and not choice["message"].get("tool_calls"):
        answer = ""
    deviated = answer == "偏航"
    if choice["finish_reason"] != "stop" or not isinstance(answer, str):
        raise ValueError(f"Incomplete text response: {choice!r}")
    if not deviated and not (instruction.startswith(answer) and answer.startswith(progress)):
        raise ValueError(f"Invalid instruction prefix: {answer!r}")
    return dict(images=images, progress_at_A=progress, answer=answer, deviated=deviated,
                committed_progress=progress if deviated else answer, raw_response=raw,
                request_s=received-sent, end_to_end_s=perf_counter()-start, retries=attempt)


def run_case(task, cfg, prompt, folder):
    capture = Path(task["capture"])
    instruction = read(capture / "episode.json")["instruction"].strip()
    save(folder / "instruction.json", instruction)
    previous, progress = 0, ""
    start = perf_counter()
    with (folder / "calls.jsonl").open("x") as log:
        for count, current in enumerate(task["nodes"], 1):
            frames = list(dict.fromkeys(prior.rxr_node_deviation.uniform_eight(previous, current)))
            row = judge(cfg, prompt, instruction, progress, capture, frames)
            row.update(A=previous, B=current, terminal=current == task["terminal"],
                       available_at=min(current // 6 * 6 + 5, task["terminal"]))
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
            log.flush()
            print(f"VALID gpu={cfg['gpu']} {task['case']} F{previous}->F{current} {row['request_s']:.2f}s", flush=True)
            if row["deviated"]:
                break
            previous, progress = current, row["committed_progress"]
    return dict(status="completed", calls=count, last_B=current, deviated=row["deviated"],
                terminal_reviewed=row["terminal"], case_wall_s=perf_counter()-start)


def release_new_server(server):
    pid = server["pid"]
    cmdline = Path(f"/proc/{pid}/cmdline")
    if cmdline.exists() and cmdline.read_bytes().split(b"\0")[:-1] == [os.fsencode(x) for x in server["command"]]:
        os.kill(pid, signal.SIGTERM)


def main():
    start = perf_counter()
    frozen = read(FROZEN)
    tasks = frozen["tasks"]
    assert len(tasks) == len({t["episode_id"] for t in tasks}) == 30
    OUT.mkdir(parents=True, exist_ok=False)
    server = read(NEW_SERVER)
    endpoints = [f"http://127.0.0.1:{server['port']}/v1/chat/completions", frozen["endpoint"]]
    hashes = {}
    for source in [Path(__file__), HERE / "prompt_en.txt", FROZEN, NEW_SERVER, Path(prior.__file__),
                   Path(prior.rxr_node_deviation.__file__)]:
        relative = source.relative_to(ROOT)
        dest = OUT / "source" / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        hashes[str(relative)] = sha256(source.read_bytes()).hexdigest()
    revision = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True).strip()
    save(OUT/"plan.json", dict(tasks=tasks, endpoints=endpoints, git_head=revision, source_sha256=hashes,
                               model=frozen["model"], seed=frozen["seed"], habitat_seed=frozen["habitat_seed"]))
    prompt = (HERE / "prompt_en.txt").read_text()
    queue = Queue()
    for task in tasks[2:]:
        queue.put(task)

    def worker(gpu):
        cfg = dict(frozen, gpu=gpu, endpoint=endpoints[gpu])
        task = tasks[gpu]
        cases = {}
        try:
            if gpu == 0:
                health = endpoints[0].split("/v1/")[0] + "/health"
                for _ in range(300):
                    try:
                        with prior.OPENER.open(health, timeout=3) as response:
                            if response.status == 200:
                                break
                    except OSError:
                        sleep(2)
                else:
                    raise RuntimeError("GPU 0 did not become ready")
            while True:
                case = task["case"]
                folder = OUT / case
                folder.mkdir()
                try:
                    result = run_case(task, cfg, prompt, folder)
                except (OSError, ValueError) as exc:
                    result = dict(status="technical_skip", error=str(exc))
                    print("ERROR", gpu, case, str(exc), flush=True)
                result.update(gpu=gpu, episode_id=task["episode_id"])
                save(folder/"result.json", result)
                cases[case] = result
                try:
                    task = queue.get_nowait()
                except Empty:
                    break
        finally:
            if gpu == 0:
                release_new_server(server)
        return cases

    with ThreadPoolExecutor(max_workers=2) as pool:
        parts = list(pool.map(worker, [0, 1]))
    cases = dict(sorted({key: val for part in parts for key, val in part.items()}.items()))
    save(OUT/"summary.json", dict(cases=cases, planned=len(tasks), wall_s=perf_counter()-start,
                                  completed=sum(v["status"]=="completed" for v in cases.values()),
                                  technical_skips=sum(v["status"]=="technical_skip" for v in cases.values()),
                                  alarms=sum(v.get("deviated", False) for v in cases.values())))


if __name__ == "__main__":
    main()
