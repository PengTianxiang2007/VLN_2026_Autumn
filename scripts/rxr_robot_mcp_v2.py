"""Tool v2: Codex MCP tools for the RxR checkpoint recovery simulator."""
import argparse
import json
import socket
import threading
import uuid
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import Context, Image, MCPServer
from mcp_types import CallToolResult, TextContent, ToolAnnotations


class RecoveryTools:
    def __init__(self, endpoint):
        info = json.loads(endpoint.read_bytes())
        if info.get("status") != "ready" or info.get("task") != "checkpoint_recovery":
            raise ValueError("Tool v2 requires a live checkpoint recovery endpoint.")
        self.socket = info["socket"]
        self.folder = endpoint.parent
        self.client = uuid.uuid4()
        self.lock = threading.Lock()
        self.remaining = None

    def native(self, request_id, index, method, action=None, **params):
        # Distinct IDs for each movement; retrying the same native request is idempotent.
        key = str(uuid.uuid5(self.client, f"{request_id}/{index}"))
        request = dict(id=key, method=method, action=action, **params)
        with socket.socket(socket.AF_UNIX) as conn:
            conn.settimeout(120)
            conn.connect(self.socket)
            conn.sendall(json.dumps(request).encode() + b"\n")
            with conn.makefile("rb") as stream:
                reply = json.loads(stream.readline())
        if "error" in reply:
            raise ValueError(reply["error"])
        result = reply["result"]
        if "remaining" in result:
            self.remaining = result["remaining"]
        path = reply.get("image_path")
        if path is None and "sequence" in result:
            path = self.folder / "frames" / f"{result['sequence']:05d}.png"
        return result, path

    @staticmethod
    def response(result, images):
        content = [TextContent(type="text", text=json.dumps(result))]
        content.extend(Image(path=Path(path)).to_image_content() for path in images)
        return CallToolResult(content=content)

    def read(self, request_id, method, **params):
        with self.lock:
            result, path = self.native(request_id, 0, method, **params)
            return self.response(result, [path] if path else [])

    def step(self, request_id, action, count, show):
        if type(count) is not int or count < 1 or (action == "finish_return" and count != 1):
            raise ValueError("count must be positive; STOP takes count=1.")
        selected = {count} if show is None else set(show)
        if any(type(i) is not int or not 1 <= i <= count for i in selected):
            raise ValueError("show must list step indices between 1 and count.")
        with self.lock:
            if self.remaining is None and count > 1:
                self.native(request_id, 0, "observe")
            if action != "finish_return" and self.remaining is not None and count > self.remaining:
                raise ValueError(f"Only {self.remaining} movements remain. Reduce count.")
            images, frames = [], []
            for index in range(1, count + 1):
                result, path = self.native(request_id, index, "step", action)
                if index in selected or (show is None and result["status"] != "ready"):
                    images.append(path)
                    frames.append(result["frame_id"])
                if result["status"] != "ready":
                    break
            result = dict(result, tool_version="v2", executed=index, returned_frame_ids=frames)
            record = dict(action=action, count=count, show=show, **result)
            with (self.folder / "tool_v2_calls.jsonl").open("a") as log:
                log.write(json.dumps(record) + "\n")
            return self.response(result, images)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", type=Path, required=True)
    robot = RecoveryTools(parser.parse_args().endpoint)
    server = MCPServer("rxr-tool-v2")
    read_only = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

    @server.tool(annotations=read_only)
    def observe(ctx: Context) -> CallToolResult:
        """See the current front RGB and action budget without moving."""
        return robot.read(ctx.request_id, "observe")

    @server.tool(annotations=read_only)
    def read_checkpoints(ctx: Context) -> CallToolResult:
        """Read this episode's deduplicated checkpoints, frame IDs and tentative semantic progress."""
        return robot.read(ctx.request_id, "read_checkpoints")

    @server.tool(annotations=read_only)
    def get_past_frame(frame_id: int, ctx: Context) -> CallToolResult:
        """View one already experienced front RGB by frame ID without moving."""
        return robot.read(ctx.request_id, "get_past_frame", frame_id=frame_id)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                                             idempotentHint=False, openWorldHint=False))
    def step(action: Literal["forward", "turn_left", "turn_right", "finish_return"], ctx: Context,
             count: int = 1, show: list[int] | None = None) -> CallToolResult:
        """Tool v2. Execute one or more repetitions of a native action in order.
        count defaults to 1. show contains 1-based steps whose images to return in chronological order.
        Omit show for the final view only. Use [] for status only. E.g. forward count=8, show=[3,8].
        Use batches when you can plan ahead. For a decision that depends on an image, end the batch
        there. All intermediate images are saved and available by frame ID. finish_return sends STOP.
        """
        return robot.step(ctx.request_id, action, count, show)

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
