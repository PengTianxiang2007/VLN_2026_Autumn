"""Codex stdio MCP tools for an attached VLNVerse H1 (Python MCP SDK 2.x)."""
import argparse
import json
import socket
import uuid
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import Context, Image, MCPServer
from mcp_types import CallToolResult, TextContent, ToolAnnotations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", type=Path, required=True)
    args = parser.parse_args()
    endpoint = json.loads(args.endpoint.read_bytes())
    if endpoint["status"] != "ready":
        raise RuntimeError("The selected H1 tool service is detached.")
    server = MCPServer("vlnverse")
    client_id = uuid.uuid4()

    def call(method, action, ctx, **parameters):
        request_id = str(uuid.uuid5(client_id, str(ctx.request_id)))
        request = dict(id=request_id, method=method, action=action, **parameters)
        with socket.socket(socket.AF_UNIX) as conn:
            conn.settimeout(120)
            conn.connect(endpoint["socket"])
            conn.sendall(json.dumps(request).encode() + b"\n")
            with conn.makefile("rb") as response:
                reply = json.loads(response.readline(65536))
        if "error" in reply:
            raise ValueError(reply["error"])
        result = reply["result"]
        content = [TextContent(type="text", text=json.dumps(result))]
        if "image_path" in reply:
            content.append(Image(path=Path(reply["image_path"])).to_image_content())
        elif "sequence" in result:
            image = args.endpoint.parent / "frames" / f"{result['sequence']:05d}.png"
            content.append(Image(path=image).to_image_content())
        return CallToolResult(content=content)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def observe(ctx: Context) -> CallToolResult:
        """See the current 640x480 H1 front RGB at this action boundary. Advances zero physics ticks."""
        return call("observe", None, ctx)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                                             idempotentHint=False, openWorldHint=False))
    def step(action: Literal["forward", "turn_left", "turn_right", "finish_return"], ctx: Context) -> CallToolResult:
        """Execute one native H1 movement and return the resulting front RGB and status.
        finish_return declares that the completion condition in the current task has been met.
        In full-route recovery this sends the native STOP action at the final destination.
        """
        return call("step", action, ctx)

    if endpoint.get("task") == "checkpoint_recovery":
        @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
        def read_checkpoints(ctx: Context) -> CallToolResult:
            """Read this episode's deduplicated checkpoints, frame IDs and tentative semantic progress."""
            return call("read_checkpoints", None, ctx)

        @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
        def get_past_frame(frame_id: int, ctx: Context) -> CallToolResult:
            """View one front-camera frame already experienced on this route. Does not move the robot."""
            return call("get_past_frame", None, ctx, frame_id=frame_id)

    if endpoint.get("task") == "crossing_exploration":
        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
        def move(action: Literal["forward", "turn_left", "turn_right"], count: int, ctx: Context) -> CallToolResult:
            """Execute 1–8 native steps, stopping early on blocked forward motion. Returns final front RGB."""
            return call("move", action, ctx, count=count)

        @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
        def scan(ctx: Context) -> CallToolResult:
            """See eight labeled 45-degree views at the current pose. 0 is forward, 2 right, 4 behind, 6 left."""
            return call("scan", None, ctx)

        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False))
        def describe(checkpoint: int, landmark: str, branches: list[str], ctx: Context) -> CallToolResult:
            """Create/update a Crossing. Give a stable positive ID and distinct traversable branch descriptions in stable order B1, B2, ..."""
            return call("describe", None, ctx, checkpoint=checkpoint, landmark=landmark, branches=branches)

        if endpoint.get("capture_mode") == "junction":
            @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
            def collect_junction(checkpoint: int, incoming_branch: int, visible_branches: list[int],
                                 note: str, ctx: Context) -> CallToolResult:
                """Archive only the current front RGB at the crossing. Identify the actual arrival branch and at least two entrances visible together in this frame. Describe each visible entrance in the note."""
                return call("collect", None, ctx, checkpoint=checkpoint, kind="junction", branch=incoming_branch,
                            visible_branches=visible_branches, note=note)
        else:
            @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
            def collect(checkpoint: int, kind: Literal["panorama", "approach", "offset"], views: list[int],
                        branch: int, note: str, ctx: Context) -> CallToolResult:
                """Save selected full-resolution directions (0–7) from the latest scan at this pose. For the current front view alone use [0]. For approach give the arrival branch number, otherwise 0."""
                return call("collect", None, ctx, checkpoint=checkpoint, kind=kind, views=views, branch=branch, note=note)

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
