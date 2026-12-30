"""Interleave direct and explicitly proxied replays of the fixed Codebot probe."""
import datetime, getpass, json, os, sys
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
sys.path.insert(0, str(HERE.parent / "run_20261229_api_latency_01"))
import probe, text_probe


def main():
    os.umask(0o077)
    endpoint = os.environ["https_proxy"]
    proxy = urlsplit(endpoint)
    assert proxy.hostname and proxy.port
    cases = {eid: probe.payload("stream", eid) for eid in ("11", "70")}
    last = OUT.parent / "run_20261229_api_latency_02" / "measurements.jsonl"
    sizes = {r["episode"]: r["bytes"] for r in map(json.loads, last.read_text().splitlines()) if "episode" in r}
    for eid, (_, body) in cases.items():
        assert len(probe.requests.Request("POST", "https://codebot.one/v1/responses", json=body).prepare().body) == sizes[eid]
    if not sys.stdin.isatty():
        raise RuntimeError("Use a terminal with hidden input")
    key = getpass.getpass("READY ")
    if not key.startswith("sk-") or not key.isascii():
        raise ValueError("Invalid credential format")
    good, stopped = set(), set()
    routes = ("direct", "dove")
    schedule = [("text", i, route) for i in range(1, 6)
                for route in (routes if i % 2 else routes[::-1])]
    schedule += [("vision", eid, route) for eid, order in (("11", routes), ("70", routes[::-1])) for route in order]
    class Session(probe.requests.Session):
        def post(self, *args, **kwargs):
            self.trust_env = False
            kwargs["proxies"] = {"https": endpoint} if route == "dove" else {}
            if kind == "vision":
                kwargs["timeout"] = (600, 1200)
            return super().post(*args, **kwargs)

    original = probe.HTTPSConnection.connect
    def check_connection(conn, *args, **kwargs):
        result = original(conn, *args, **kwargs)
        host, port = conn.sock.getpeername()[:2]
        via = (host, port) == (proxy.hostname, proxy.port)
        actual["route_checked"] = via == (route == "dove") and (via or port == 443)
        if not actual["route_checked"]:
            raise RuntimeError("Unexpected network route")
        return result

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "measurements.jsonl").open("x") as f, patch.object(probe.requests, "Session", Session), patch.object(probe.HTTPSConnection, "connect", check_connection):
        for kind, num, route in schedule:
            if route in stopped or (kind == "vision" and route not in good):
                continue
            t = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
            actual = dict(kind=kind, route=route, started=t, route_checked=False)
            print("starting", t, kind, num, route, flush=True)
            if kind == "text":
                row = text_probe.probe((key, "candidate", num))
                if row.get("expected_text") and actual["route_checked"]:
                    good.add(route)
            else:
                meta, body = cases[num]
                row = probe.measure(dict(meta), body, key)
            if row.get("http") in (401, 402, 403, 404, 429):
                stopped.add(route)
            line = json.dumps({**row, **actual})
            print(line, file=f, flush=True)
            print(line, flush=True)

if __name__ == "__main__":
    main()
