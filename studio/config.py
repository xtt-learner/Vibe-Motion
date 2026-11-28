"""Studio-wide configuration, binary discovery, and budget safety gates."""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv


WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(WORKSPACE_ROOT / ".env")


def _resolve_binary(env_key: str, binary_name: str, fallbacks: list[str]) -> str | None:
    env_val = os.getenv(env_key, "").strip()
    if env_val and Path(env_val).exists():
        return str(Path(env_val))
    which_val = shutil.which(binary_name)
    if which_val:
        return which_val
    for candidate in fallbacks:
        if Path(candidate).exists():
            return str(Path(candidate))
    return None


@dataclass(frozen=True)
class StudioConfig:
    workspace_root: Path
    episodes_dir: Path
    remotion_dir: Path
    assets_dir: Path
    python_bin: str
    blender_bin: str | None
    ffmpeg_bin: str | None
    ffprobe_bin: str | None
    texlive_bin_dir: str | None
    node_bin: str | None
    npx_bin: str | None
    browser_bin: str | None
    allow_paid_apis: bool
    max_episode_budget_usd: float
    tts_provider: str
    tts_voice_en: str
    edge_tts_voice_en: str
    music_provider: str
    custom_bgm_path: str
    sfx_provider: str

    def build_runtime_env(self) -> dict[str, str]:
        """Return OS environment enriched with FFmpeg, TeX Live, and Node paths."""
        env = os.environ.copy()
        extra_dirs: list[str] = []
        if self.ffmpeg_bin:
            extra_dirs.append(str(Path(self.ffmpeg_bin).parent))
        if self.texlive_bin_dir and Path(self.texlive_bin_dir).exists():
            extra_dirs.append(self.texlive_bin_dir)
        if self.node_bin:
            extra_dirs.append(str(Path(self.node_bin).parent))
        if extra_dirs:
            env["PATH"] = os.pathsep.join(extra_dirs + [env.get("PATH", "")])
        return env


def get_config() -> StudioConfig:
    venv_py = WORKSPACE_ROOT / ".venv" / "Scripts" / "python.exe"
    python_bin = str(venv_py) if venv_py.exists() else shutil.which("python") or "python"

    blender_bin = _resolve_binary(
        "STUDIO_BLENDER_BIN",
        "blender",
        [
            r"E:\Blender\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 4.4\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe",
        ],
    )
    ffmpeg_bin = _resolve_binary(
        "STUDIO_FFMPEG_BIN",
        "ffmpeg",
        [r"F:\anaconda\Library\bin\ffmpeg.exe", r"C:\ffmpeg\bin\ffmpeg.exe"],
    )
    ffprobe_bin = _resolve_binary(
        "STUDIO_FFPROBE_BIN",
        "ffprobe",
        [r"F:\anaconda\Library\bin\ffprobe.exe", r"C:\ffmpeg\bin\ffprobe.exe"],
    )
    texlive_dir = os.getenv("STUDIO_TEXLIVE_BIN_DIR", r"E:\texlive\2025\bin\windows").strip()
    if not Path(texlive_dir).exists():
        pdflatex_path = shutil.which("pdflatex")
        texlive_dir = str(Path(pdflatex_path).parent) if pdflatex_path else ""

    node_bin = _resolve_binary(
        "STUDIO_NODE_BIN",
        "node",
        [r"C:\Users\xtt\AppData\Local\Programs\nodejs-portable\node-v24.16.0-win-x64\node.exe"],
    )
    npx_bin = None
    if node_bin:
        candidate_npx = Path(node_bin).parent / ("npx.cmd" if os.name == "nt" else "npx")
        if candidate_npx.exists():
            npx_bin = str(candidate_npx)
    if not npx_bin:
        npx_bin = shutil.which("npx")

    browser_bin = _resolve_binary(
        "STUDIO_BROWSER_BIN",
        "chrome",
        [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ],
    )

    allow_paid = os.getenv("ALLOW_PAID_APIS", "false").strip().lower() in {"1", "true", "yes"}
    max_budget = float(os.getenv("MAX_EPISODE_BUDGET_USD", "0.0") or "0.0")

    return StudioConfig(
        workspace_root=WORKSPACE_ROOT,
        episodes_dir=WORKSPACE_ROOT / "episodes",
        remotion_dir=WORKSPACE_ROOT / "remotion",
        assets_dir=WORKSPACE_ROOT / "assets",
        python_bin=python_bin,
        blender_bin=blender_bin,
        ffmpeg_bin=ffmpeg_bin,
        ffprobe_bin=ffprobe_bin,
        texlive_bin_dir=texlive_dir or None,
        node_bin=node_bin,
        npx_bin=npx_bin,
        browser_bin=browser_bin,
        allow_paid_apis=allow_paid,
        max_episode_budget_usd=max_budget,
        tts_provider=os.getenv("TTS_PROVIDER", "windows_sapi").strip(),
        tts_voice_en=os.getenv("TTS_VOICE_EN", "Microsoft Zira Desktop").strip(),
        edge_tts_voice_en=os.getenv("EDGE_TTS_VOICE_EN", "en-US-AndrewMultilingualNeural").strip(),
        music_provider=os.getenv("MUSIC_PROVIDER", "local_library").strip(),
        custom_bgm_path=os.getenv("CUSTOM_BGM_PATH", "").strip(),
        sfx_provider=os.getenv("SFX_PROVIDER", "local_library").strip(),
    )
