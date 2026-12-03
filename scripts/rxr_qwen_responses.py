"""Translate the Codex response schema to vLLM's equivalent structured_outputs field."""
import argparse
import asyncio
from contextlib import suppress
import json
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, web

PORTS = {"0": 41993, "1": 49049}


async def upstream_session(app):
    async with ClientSession(timeout=ClientTimeout(total=None, sock_connect=5)) as session:
        app["upstream"] = session
        yield


async def responses(request):
    body = await request.json()
    gpu = request.match_info["gpu"]
    if body.get("model") != "route53-qwen27b":
        raise web.HTTPBadRequest(text="This endpoint serves route53-qwen27b.")
    # Codex advertises MCP tools in Responses namespaces. Qwen's template
    # expects one flat function declaration per tool, including its parameters.
    functions = []
    namespaces = {}
    tools = body.get("tools", [])
    stage = request.headers.get("X-RxR-Stage")
    recovery = stage in {"recovery", "checkpoint_recovery"}
    expected = {"observe", "step"}
    if stage == "checkpoint_recovery":
        expected.update(("read_checkpoints", "get_past_frame"))
    for tool in tools:
        if tool["type"] == "namespace":
            for function in tool["tools"]:
                if recovery and tool["name"] != "mcp__rxr":
                    continue
                alias = function["name"] if tool["name"] == "mcp__rxr" else tool["name"] + "__" + function["name"]
                namespaces[alias] = (tool["name"], function["name"])
                functions.append(dict(function, name=alias))
        elif recovery:
            for action in expected:
                if tool.get("name") == "mcp__rxr__" + action:
                    namespaces[action] = (None, tool["name"])
                    functions.append(dict(tool, name=action))
        else:
            functions.append(tool)
    if recovery and set(namespaces) != expected:
        names = [t.get("name", t["type"]) for t in tools]
        print(f"GPU{gpu} missing recovery tool declarations: {names}", flush=True)
        raise web.HTTPBadRequest(text="Codex tool declarations do not match the recovery protocol")
    if functions:
        body["tools"] = functions
    for item in body.get("input", []):
        if isinstance(item, dict) and item.get("type") == "function_call" and item.get("namespace"):
            namespace = item.pop("namespace")
            if namespace != "mcp__rxr":
                item["name"] = namespace + "__" + item["name"]
    if stage == "checkpoint_recovery":
        # Represent multimodal tool output using text tool replies and image messages
        # so the original RGB reaches vLLM's vision encoder.
        items = []
        for item in body.get("input", []):
            items.append(item)
            if not isinstance(item, dict):
                continue
            output = item.get("output")
            if item.get("type") == "function_call_output" and isinstance(output, list):
                visual = [part for part in output if part.get("type") == "input_image"]
                item["output"] = "\n".join(part["text"] for part in output if part.get("type") == "input_text")
                if visual:
                    items.append({"role":"user", "content":visual})
        if isinstance(body.get("input"), list):
            body["input"] = items
            images = sum(1 for it in items if isinstance(it, dict) and isinstance(it.get("content"),list)
                         for part in it["content"] if part.get("type")=="input_image")
            print(f"GPU{gpu} checkpoint tools={sorted(namespaces)} input_images={images}", flush=True)
    fmt = (body.get("text") or {}).get("format") or {}
    if fmt.get("type") == "json_schema":
        # vLLM 0.19.1 loses the schema alias serializing ResponseCreatedEvent.
        # Its native structured_outputs option enforces the identical grammar.
        body["structured_outputs"] = {"json": fmt["schema"]}
        del body["text"]["format"]
        if not body["text"]:
            del body["text"]
    url = f"http://127.0.0.1:{PORTS[gpu]}/v1/responses"
    streaming = body.get("stream", False)
    body["stream"] = False
    async def fetch():
        async with request.app["upstream"].post(url, json=body) as result:
            return result.status, await result.read()

    if not streaming:
        status, raw = await fetch()
        return web.Response(status=status, body=raw, content_type="application/json")

    # Return SSE headers immediately. Keep the connection alive while vLLM builds
    # the complete response needed to reliably serialize both text and tool calls.
    response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
    await response.prepare(request)
    await response.write(b": waiting for local inference\n\n")
    pending = asyncio.create_task(fetch())
    try:
        while not pending.done():
            done, _ = await asyncio.wait([pending], timeout=10)
            if not done:
                await response.write(b": local inference in progress\n\n")
        status, raw = pending.result()
    finally:
        if not pending.done():
            pending.cancel()
            with suppress(asyncio.CancelledError):
                await pending
    if status != 200:
        msg = raw.decode(errors="replace")[:2000]
        await response.write(("event: error\ndata: " + json.dumps(
            {"type":"error", "code":str(status), "message":msg}) + "\n\n").encode())
        return response
    model_response = json.loads(raw)
    for item in model_response.get("output", []):
        if item.get("type") == "function_call" and item["name"] in namespaces:
            namespace, item["name"] = namespaces[item["name"]]
            if namespace:
                item["namespace"] = namespace
    seq = 0
    async def emit(kind, **payload):
        nonlocal seq
        event = dict(type=kind, sequence_number=seq, **payload)
        seq += 1
        line = json.dumps(event, ensure_ascii=False)
        await response.write(f"event: {kind}\ndata: {line}\n\n".encode())
    await emit("response.created", response=dict(model_response, status="in_progress", output=[]))
    for index, item in enumerate(model_response.get("output", [])):
        await emit("response.output_item.added", output_index=index, item=item)
        await emit("response.output_item.done", output_index=index, item=item)
    await emit("response." + model_response["status"], response=model_response)
    await response.write_eof()
    return response


async def main(receipt, port):
    app = web.Application(client_max_size=1024**3)
    app.cleanup_ctx.append(upstream_session)
    app.router.add_post(r"/gpu{gpu:[01]}/v1/responses", responses)
    runner = web.AppRunner(app, access_log=None, handler_cancellation=True)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    receipt.write_text(str(runner.addresses[0][1]) + "\n")
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("port_file", type=Path)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--gpu0-upstream", type=int)
    args = parser.parse_args()
    if args.gpu0_upstream is not None:
        PORTS["0"] = args.gpu0_upstream
    asyncio.run(main(args.port_file, args.port))
