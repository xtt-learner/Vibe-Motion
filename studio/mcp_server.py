"""Lightweight Stdio MCP Server exposing PaperVideoStudio status & stage tools to Antigravity."""
from __future__ import annotations

import json
import sys
from studio.config import get_config
from studio.env_check import run_environment_check
from studio.episode import EpisodeWorkspace


TOOLS = [
    {
        "name": "pvs_env_status",
        "description": "Check PaperVideoStudio Manim, Blender, Remotion, FFmpeg, LaTeX, and budget gate status.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "pvs_episode_status",
        "description": "Read the 14-stage checkpoint state.json of an episode.",
        "inputSchema": {
            "type": "object",
            "properties": {"episode_id": {"type": "string", "description": "e.g. 001_3dgs"}},
            "required": ["episode_id"],
        },
    },
]


def _handle_rpc(req: dict) -> dict | None:
    method = req.get("method")
    msg_id = req.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "paper-video-studio-mcp", "version": "1.0.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        cfg = get_config()
        if name == "pvs_env_status":
            data = run_environment_check(cfg, write_report=False)
        elif name == "pvs_episode_status":
            ep = EpisodeWorkspace(args["episode_id"], cfg=cfg)
            data = ep.load_state()
        else:
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Unknown tool {name}"}}
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}]},
        }
    if msg_id is not None:
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
    return None


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = _handle_rpc(json.loads(line))
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
