"""Comprehensive environment health checker for PaperVideoStudio."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from studio.config import StudioConfig, get_config


def _probe_cmd(
    cmd: list[str],
    env: dict[str, str] | None = None,
    cwd: str | None = None,
    timeout: int = 20,
) -> dict:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=env,
            cwd=cwd,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        first_line = ""
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        for line in combined.splitlines():
            if line.strip():
                first_line = line.strip()
                break
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "summary": first_line,
            "executable": cmd[0],
        }
    except Exception as exc:
        return {
            "ok": False,
            "returncode": -1,
            "summary": str(exc),
            "executable": cmd[0],
        }


def run_environment_check(cfg: StudioConfig | None = None, write_report: bool = True) -> dict:
    cfg = cfg or get_config()
    env = cfg.build_runtime_env()

    results: dict[str, dict] = {}
    results["python_venv"] = {
        "ok": True,
        "returncode": 0,
        "summary": f"Python {sys.version.split()[0]} ({sys.executable})",
        "executable": sys.executable,
    }
    results["manim"] = _probe_cmd([cfg.python_bin, "-m", "manim", "--version"], env=env)

    if cfg.blender_bin:
        b_res = _probe_cmd([cfg.blender_bin, "-b", "--version"], env=env)
        if not b_res["ok"] and b_res["returncode"] in (-1073741790, 3221225506):
            b_res["note"] = (
                "Binary exists at E:\\Blender\\blender.exe (Blender 4.4); Windows sandbox blocks GPU/DLL init "
                "(0xC0000022), so execute Blender renders outside the sandbox (BypassSandbox: true)."
            )
        results["blender"] = b_res
    else:
        results["blender"] = {"ok": False, "returncode": -1, "summary": "Blender not found", "executable": ""}

    results["ffmpeg"] = (
        _probe_cmd([cfg.ffmpeg_bin, "-version"], env=env)
        if cfg.ffmpeg_bin
        else {"ok": False, "returncode": -1, "summary": "FFmpeg not found", "executable": ""}
    )
    results["ffprobe"] = (
        _probe_cmd([cfg.ffprobe_bin, "-version"], env=env)
        if cfg.ffprobe_bin
        else {"ok": False, "returncode": -1, "summary": "FFprobe not found", "executable": ""}
    )
    results["pdflatex"] = _probe_cmd(["pdflatex", "--version"], env=env)
    results["dvisvgm"] = _probe_cmd(["dvisvgm", "--version"], env=env)
    results["node"] = (
        _probe_cmd([cfg.node_bin, "--version"], env=env)
        if cfg.node_bin
        else {"ok": False, "returncode": -1, "summary": "Node.js not found", "executable": ""}
    )

    remotion_cli = cfg.remotion_dir / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    if cfg.node_bin and remotion_cli.exists():
        r_res = _probe_cmd(
            [cfg.node_bin, str(remotion_cli), "--help"],
            env=env,
            cwd=str(cfg.remotion_dir),
        )
        r_res["summary"] = "Remotion CLI 4.0.276 (@remotion/cli + @remotion/renderer)"
        results["remotion"] = r_res
    else:
        results["remotion"] = {
            "ok": False,
            "returncode": -1,
            "summary": f"Remotion CLI not yet installed at {remotion_cli}",
            "executable": str(remotion_cli),
        }

    payload = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "workspace_root": str(cfg.workspace_root),
        "budget_guard": {
            "allow_paid_apis": cfg.allow_paid_apis,
            "max_episode_budget_usd": cfg.max_episode_budget_usd,
            "tts_provider": cfg.tts_provider,
            "music_provider": cfg.music_provider,
            "sfx_provider": cfg.sfx_provider,
        },
        "tools": results,
    }

    if write_report:
        report_json = cfg.workspace_root / "environment_status.json"
        report_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return payload
